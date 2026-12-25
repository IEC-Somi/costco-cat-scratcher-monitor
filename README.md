# Costco 貓抓柱到貨監測

追蹤 Costco Taiwan「酒瓶造型貓抓柱」（商品編號 `1935078`），在 GitHub Pages 顯示最新狀態和最多 365 筆檢查紀錄。

## 自動監測

GitHub Actions 每日於台灣時間 **08:00 和 20:00** 執行（UTC cron 為 `00:00`、`12:00`）。排程由 GitHub Actions 執行，繁忙時可能稍有延遲；也可以在 Actions 頁面手動執行。

監測使用 Costco Taiwan 的商品 API。只有商品資料明確回報 `inStock` 或 `lowStock` 且商品可購買時，才會顯示有貨；API 錯誤、商品未列出或資料格式不明時會記錄為「待確認」，不會當成有貨。

每次執行更新 `site/data/status.json`、`site/data/history.json` 和用於避免重複通知的 `data/monitor-state.json`，並部署網站。頁面網址：

<https://iec-somi.github.io/costco-cat-scratcher-monitor/>

## 設定有貨電子郵件通知

未設定郵件 Secrets 時，監測和網站仍會正常運作，但不會寄信。前往 repository **Settings → Secrets and variables → Actions → New repository secret**，新增以下 Secrets：

| Secret 名稱 | 用途 |
| --- | --- |
| `SMTP_HOST` | 郵件服務的 SMTP 主機 |
| `SMTP_PORT` | SMTP 連接埠；未設定時使用 `587`（可用 `465` 搭配 SSL） |
| `SMTP_USERNAME` | SMTP 登入帳號，也作為寄件者地址 |
| `SMTP_PASSWORD` | SMTP 密碼或應用程式專用密碼 |
| `NOTIFY_EMAIL` | 接收有貨通知的電子郵件地址 |

請使用郵件服務提供的 SMTP 設定；不要把密碼或收件地址寫進程式碼。所有 Secrets 設定完成後，下一次確認有貨時會寄出通知。相同的連續有貨狀態只通知一次；Costco 明確回報無貨後，之後再次有貨會重新通知。短暫的 API「待確認」不會重複觸發上一個有貨狀態的通知。

## 本機測試

需要 Python 3.12 或更新版本：

```sh
python -m unittest discover -s tests -v
```

## GitHub Pages

網站由 `.github/workflows/monitor-and-deploy.yml` 的 GitHub Actions 部署。Repository 的 Pages 建置來源需設為 **GitHub Actions**；部署工作流程會透過 Pages Actions 上傳和發布 `site/` 目錄。
