import os
import time
from flask import Flask, request, jsonify, render_template_string, Response
from google import genai
from google.genai import types

app = Flask(__name__)

HTML_PAGE = """
<!doctype html>
<html lang="az">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Akif AI</title>
  <style>
    body { background: #111; color: #fff; font-family: Arial, sans-serif; max-width: 720px; margin: 24px auto; padding: 0 16px; }
    .status-bar { padding: 8px 12px; border-radius: 8px; margin-bottom: 12px; font-size: 14px; background: #1c2b22; color: #8ef5b5; }
    .status-bar.offline { background: #331d1d; color: #ff9c9c; }
    textarea { width: 100%; height: 110px; background: #1e1e1e; color: #fff; border: 1px solid #333; border-radius: 8px; padding: 12px; box-sizing: border-box; }
    .file-row { margin-top: 10px; display: flex; flex-direction: column; gap: 8px; }
    input[type="file"] { background: #1a1a1a; color: #ddd; border: 1px solid #333; border-radius: 8px; padding: 8px; }
    #preview { max-width: 100%; max-height: 240px; border-radius: 8px; display: none; margin-top: 6px; border: 1px solid #333; }
    button { background: #2e8b57; color: #fff; border: none; border-radius: 8px; padding: 10px 18px; margin-top: 12px; cursor: pointer; font-size: 15px; }
    #out { margin-top: 16px; padding: 14px; background: #1a1a1a; border-radius: 8px; white-space: pre-wrap; min-height: 24px; line-height: 1.5; }
    #queueInfo { margin-top: 8px; font-size: 13px; color: #bbb; }
  </style>
</head>
<body>
  <h1>Akif AI</h1>
  <div id="netStatus" class="status-bar">İnternet yoxlanılır...</div>

  <textarea id="msg" placeholder="Sualı yaz və ya dərs şəklini seç..."></textarea>

  <div class="file-row">
    <input type="file" id="imgInput" accept="image/*">
    <img id="preview" alt="Seçilmiş dərs şəkli">
  </div>

  <button id="sendBtn" onclick="handleSend()">Göndər</button>
  <div id="queueInfo"></div>
  <div id="out"></div>

  <script>
    const DB_NAME = "akif_ai_offline_db";
    const STORE_NAME = "pending_tasks";
    let selectedImageData = null;

    function updateNetStatus() {
      const bar = document.getElementById("netStatus");
      if (navigator.onLine) {
        bar.textContent = "Onlayn: Sorğular birbaşa göndərilir.";
        bar.className = "status-bar";
        flushQueue();
      } else {
        bar.textContent = "İnternet yoxdur: Dərs şəkli və sual yadda saxlanacaq, internet gələn kimi göndəriləcək.";
        bar.className = "status-bar offline";
      }
      refreshQueueInfo();
    }

    document.getElementById("imgInput").addEventListener("change", function (e) {
      const file = e.target.files && e.target.files[0];
      const prev = document.getElementById("preview");
      if (!file) {
        selectedImageData = null;
        prev.style.display = "none";
        return;
      }
      const reader = new FileReader();
      reader.onload = function () {
        selectedImageData = {
          base64: reader.result.split(",")[1],
          mimeType: file.type || "image/jpeg",
          name: file.name
        };
        prev.src = reader.result;
        prev.style.display = "block";
      };
      reader.readAsDataURL(file);
    });

    function openDB() {
      return new Promise((resolve, reject) => {
        const req = indexedDB.open(DB_NAME, 1);
        req.onupgradeneeded = () => {
          const db = req.result;
          if (!db.objectStoreNames.contains(STORE_NAME)) {
            db.createObjectStore(STORE_NAME, { keyPath: "id", autoIncrement: true });
          }
        };
        req.onsuccess = () => resolve(req.result);
        req.onerror = () => reject(req.error);
      });
    }

    async function saveTaskToQueue(task) {
      const db = await openDB();
      return new Promise((resolve, reject) => {
        const tx = db.transaction(STORE_NAME, "readwrite");
        tx.objectStore(STORE_NAME).add(task);
        tx.oncomplete = () => resolve();
        tx.onerror = () => reject(tx.error);
      });
    }

    async function getAllQueuedTasks() {
      const db = await openDB();
      return new Promise((resolve, reject) => {
        const tx = db.transaction(STORE_NAME, "readonly");
        const req = tx.objectStore(STORE_NAME).getAll();
        req.onsuccess = () => resolve(req.result || []);
        req.onerror = () => reject(req.error);
      });
    }

    async function deleteQueuedTask(id) {
      const
