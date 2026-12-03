// app.html（アプリ本体。Artifact版と同じ中身）から GitHub Pages 用の index.html を作る。
// 使い方: node build-web.js [元のHTML]   （省略時は app.html）
const fs = require("fs");
const path = require("path");
const src = process.argv[2] || path.join(__dirname, "app.html");
// ホーム画面に置いたときのアイコン。iPhone は apple-touch-icon の PNG しか見ない。
const head = '<!doctype html><html lang="ja"><head><meta charset="utf-8">' +
  '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">' +
  '<link rel="icon" href="icon.svg" type="image/svg+xml">' +
  '<link rel="icon" href="icon-192.png" sizes="192x192" type="image/png">' +
  '<link rel="apple-touch-icon" href="icon-180.png">' +
  '<link rel="manifest" href="manifest.webmanifest">' +
  '<meta name="apple-mobile-web-app-title" content="MyCinemaMenu">' +
  '<meta name="theme-color" content="#f2f3f6" media="(prefers-color-scheme: light)">' +
  '<meta name="theme-color" content="#0f1116" media="(prefers-color-scheme: dark)">' +
  '<style>*,*::before,*::after{box-sizing:border-box}body{margin:0}</style></head><body>\n';
const body = fs.readFileSync(src, "utf8").replace(/^﻿/, "");
fs.writeFileSync(path.join(__dirname, "index.html"), head + body + "\n</body></html>\n");
console.log("index.html <- " + src);
