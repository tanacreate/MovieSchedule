// app.html（アプリ本体。Artifact版と同じ中身）から GitHub Pages 用の index.html を作る。
// 使い方: node build-web.js [元のHTML]   （省略時は app.html）
const fs = require("fs");
const path = require("path");
const src = process.argv[2] || path.join(__dirname, "app.html");
const head = '<!doctype html><html lang="ja"><head><meta charset="utf-8">' +
  '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">' +
  '<style>*,*::before,*::after{box-sizing:border-box}body{margin:0}</style></head><body>\n';
const body = fs.readFileSync(src, "utf8").replace(/^﻿/, "");
fs.writeFileSync(path.join(__dirname, "index.html"), head + body + "\n</body></html>\n");
console.log("index.html <- " + src);
