// app.html（アプリ本体。Artifact版と同じ中身）から GitHub Pages 用の index.html を作る。
// 使い方: node build-web.js [元のHTML]   （省略時は app.html）
const fs = require("fs");
const path = require("path");
const src = process.argv[2] || path.join(__dirname, "app.html");
const SITE = "https://tanacreate.github.io/MovieSchedule/";

// 検索結果に出る文字。題は「何ができるか」を先に、名前をあとに置く。
const TITLE = "映画をハシゴする組み合わせを探す｜MyCinemaMenu";
const DESC = "関西・首都圏244館の上映スケジュールから、見たい映画と、今日ハシゴできる組み合わせ" +
  "（はしご鑑賞）を見つけるアプリ。よく行く映画館を選ぶだけ。登録なし・無料。";

// 検索エンジンに「これは無料のWebアプリ」と伝える札。見た目には出ない。
const JSONLD = {
  "@context": "https://schema.org",
  "@type": "WebApplication",
  name: "MyCinemaMenu",
  alternateName: "マイシネマメニュー",
  url: SITE,
  description: DESC,
  applicationCategory: "EntertainmentApplication",
  operatingSystem: "Any",
  browserRequirements: "JavaScript",
  inLanguage: "ja",
  isAccessibleForFree: true,
  offers: { "@type": "Offer", price: "0", priceCurrency: "JPY" },
  featureList: [
    "関西・首都圏244館の上映スケジュールを横断して見る",
    "1日でハシゴできる映画の組み合わせを出す",
    "よく行く映画館を登録して絞り込む",
    "気になる作品をためておく"
  ],
  about: { "@type": "Thing", name: "映画の上映スケジュール" }
};

// ホーム画面に置いたときのアイコン。iPhone は apple-touch-icon の PNG しか見ない。
// og: は LINE や X にリンクを貼ったときに出るカード。画像は丸ごとの URL でないと出ない。
const head = '<!doctype html><html lang="ja"><head><meta charset="utf-8">' +
  '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">' +
  // Google Search Console に「このサイトは自分のもの」と示す札。
  // 秘密ではなく、見えていて構わないもの。外すと所有権の確認が切れる。
  '<meta name="google-site-verification" content="7mnB3ZN9F2_rs5iEWtvmyKeZw8JSCZfYUqWs2RKqpQU">' +
  '<title>' + TITLE + '</title>' +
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
  '<script type="application/ld+json">' +
  JSON.stringify(JSONLD).replace(/</g, "\\u003c") +
  '</script>' +
  '<style>*,*::before,*::after{box-sizing:border-box}body{margin:0}</style>' +
  // 来場者数（GoatCounter）。Cookieを置かず、個人を特定するものは残さない。
  // localhost や file:// からは数えない作りなので、手元で試しても混ざらない。
  '<script data-goatcounter="https://tanacreate0914.goatcounter.com/count"' +
  ' async src="https://gc.zgo.at/count.js"></script>' +
  '</head><body>\n';

// アプリ側の <title> は body の中にある。head に入れた題と二重になるので、
// Web版だけ外す。元のファイル（app.html / Artifact版）はそのまま。
let body = fs.readFileSync(src, "utf8").replace(/^﻿/, "");
const before = body.length;
body = body.replace(/<title>[\s\S]*?<\/title>\s*/, "");
if (body.length === before) {
  console.error("app.html に <title> が見つからない。head の題と二重になるので止める。");
  process.exit(1);
}

fs.writeFileSync(path.join(__dirname, "index.html"), head + body + "\n</body></html>\n");
console.log("index.html <- " + src);

// 検索エンジンに「このサイトにはこのページがある」と渡す一覧。
// robots.txt はドメインの直下（tanacreate.github.io/robots.txt）しか読まれず、
// そこは GitHub のもので触れない。なので robots.txt は置かず、
// この sitemap.xml を Search Console に直接登録する。
const today = new Date().toISOString().slice(0, 10);
const pages = [["", "daily"], ["about.html", "monthly"]];
fs.writeFileSync(path.join(__dirname, "sitemap.xml"),
  '<?xml version="1.0" encoding="UTF-8"?>\n' +
  '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
  pages.map(function (p) {
    return '  <url><loc>' + SITE + p[0] + '</loc>' +
      '<lastmod>' + today + '</lastmod>' +
      '<changefreq>' + p[1] + '</changefreq></url>\n';
  }).join("") +
  '</urlset>\n');
console.log("sitemap.xml <- " + pages.length + " pages");
