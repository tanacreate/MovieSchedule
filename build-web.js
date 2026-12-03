// app.html（アプリ本体。Artifact版と同じ中身）から GitHub Pages 用の index.html を作る。
// 使い方: node build-web.js [元のHTML]   （省略時は app.html）
const fs = require("fs");
const path = require("path");
const src = process.argv[2] || path.join(__dirname, "app.html");
const SITE = "https://tanacreate.github.io/MovieSchedule/";
const DESC = "関西・首都圏244館の上映スケジュールから、見たい映画と、今日ハシゴできる組み合わせを見つけるアプリ。" +
  "よく行く映画館を選ぶだけ。登録なし・無料。";

// ホーム画面に置いたときのアイコン。iPhone は apple-touch-icon の PNG しか見ない。
// og: は LINE や X にリンクを貼ったときに出るカード。画像は丸ごとの URL でないと出ない。
const head = '<!doctype html><html lang="ja"><head><meta charset="utf-8">' +
  '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">' +
  '<meta name="description" content="' + DESC + '">' +
  '<meta property="og:type" content="website">' +
  '<meta property="og:site_name" content="MyCinemaMenu">' +
  '<meta property="og:title" content="MyCinemaMenu｜見たい映画を手軽に見つける">' +
  '<meta property="og:description" content="' + DESC + '">' +
  '<meta property="og:url" content="' + SITE + '">' +
  '<meta property="og:image" content="' + SITE + 'ogp.png">' +
  '<meta property="og:image:width" content="1200">' +
  '<meta property="og:image:height" content="630">' +
  '<meta property="og:image:alt" content="MyCinemaMenu — 見たい映画を手軽に見つける">' +
  '<meta property="og:locale" content="ja_JP">' +
  '<meta name="twitter:card" content="summary_large_image">' +
  '<link rel="canonical" href="' + SITE + '">' +
  '<link rel="icon" href="icon.svg" type="image/svg+xml">' +
  '<link rel="icon" href="icon-192.png" sizes="192x192" type="image/png">' +
  '<link rel="apple-touch-icon" href="icon-180.png">' +
  '<link rel="manifest" href="manifest.webmanifest">' +
  '<meta name="apple-mobile-web-app-title" content="MyCinemaMenu">' +
  '<meta name="theme-color" content="#f2f3f6" media="(prefers-color-scheme: light)">' +
  '<meta name="theme-color" content="#0f1116" media="(prefers-color-scheme: dark)">' +
  '<style>*,*::before,*::after{box-sizing:border-box}body{margin:0}</style>' +
  // 来場者数（GoatCounter）。Cookieを置かず、個人を特定するものは残さない。
  // localhost や file:// からは数えない作りなので、手元で試しても混ざらない。
  '<script data-goatcounter="https://tanacreate0914.goatcounter.com/count"' +
  ' async src="https://gc.zgo.at/count.js"></script>' +
  '</head><body>\n';
const body = fs.readFileSync(src, "utf8").replace(/^﻿/, "");
fs.writeFileSync(path.join(__dirname, "index.html"), head + body + "\n</body></html>\n");
console.log("index.html <- " + src);
