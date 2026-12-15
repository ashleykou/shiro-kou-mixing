# 混音師康小白 SHIRO KOU — Ending Fairy Audio Engineering 官方網站

以國際級混音／母帶工程師標準打造的高質感個人品牌網站，完整承接現有 Notion 五個頁面的所有資料，並內建每首歌即時 `▶︎` 試聽播放器與 YouTube MV 內嵌視窗。

---

## 網站結構
- `/` — **首頁**：個人簡介、實績數據、精選代表作品牆、Hire Me 服務入口、228 位合作歌手索引、其他資訊（Credit 寫法一鍵複製、OTT Plus 外掛、串流 Link 整合器、ISRC 指南、林正老師、教學影片）
- `/credit` — **作品經歷 Credit**：322 張作品封面牆（支援分類篩選、即時搜尋、獲獎／含 MV 篩選、封面牆／列表雙檢視）、點擊展開曲目試聽與 YouTube MV 內嵌、完整文字紀錄（獲獎紀錄、電視廣告配樂、編曲製作、講座、中日翻譯）
- `/mixing` — **Mix with me 找我混音**：完整合作流程、檔案規格、計費表格與預約資訊
- `/mastering` — **Online Mastering 線上母帶後期處理**：母帶服務說明、工作模式、輸出規格（含 DDP）、費用標準
- `/gear` — **康小白錄音器材筆記**：透過導覽列次要小標籤進入的 8 篇經典器材歷史筆記入口

---

## 本機預覽方式
在專案根目錄執行：

```bash
python3 -m http.server 8080 --directory public
```

開啟瀏覽器前往 `http://localhost:8080` 即可預覽完整網站。

---

## 未來如何透過現有 Notion 持續維護更新
您**不需要**重建 Notion Database，只要照原本的習慣在 Notion 編輯這五個頁面，網站就會自動解析並同步！

### 初次設定 Notion API 連線（僅需設定一次）
1. 前往 [Notion My Integrations](https://www.notion.so/my-integrations) 點擊 **New integration**，建立一個 Internal Integration。
2. 複製 **Internal Integration Secret**（`ntn_...` 開頭）。
3. 回到 Notion，分別打開以下 5 個頁面，點擊右上角 `...` → **Connections（連線）** → 加入剛建立的 Integration：
   - 入口頁 (`0f3dcee3f0494256baabe90fa39815e7`)
   - Credit (`1c1ffd9b41fd4107aae2e7715b81dddc`)
   - Mix with me (`a3987dc6b20f4400a57c10f1dc2886b5`)
   - Online Mastering (`1271afb68cbf80a7b8c6ce8ea237f8f4`)
   - 康小白錄音器材筆記 (`51aeaa8ea0e14ff481816ec20eb6feb5`)
4. 複製 `.env.example` 為 `.env.local` 並填入 `NOTION_API_KEY`。

### 執行同步
```bash
python3 scripts/sync_notion.py
```
此腳本會自動：
- 從 Notion 官方 API 拉取最新五個頁面區塊
- 將新增的專輯封面下載成靜態圖檔至 `public/assets/media/`（徹底避免 Notion 圖片網址過期破圖）
- 為新歌曲自動比對 30 秒高音質試聽音檔與 YouTube MV
- 重新產出 `public/data/site-data.json`

### 手動指定或覆寫單一歌曲音檔／MV
若想手動覆寫某首歌的 YouTube ID 或試聽連結，只需編輯 `data/media-overrides.json`：
```json
{
  "rel-001-t1": {
    "youtubeId": "XXXXXXXXXXX",
    "youtubeUrl": "https://www.youtube.com/watch?v=XXXXXXXXXXX"
  }
}
```

---

## 部署到 Vercel（含每日自動同步 Notion）
1. 將本專案推送至 GitHub 私人或公開儲存庫。
2. 至 [Vercel](https://vercel.com) 匯入該 GitHub 儲存庫（`vercel.json` 已預設 `outputDirectory: "public"` 與 `cleanUrls: true`，零設定即可上線）。
3. 若希望每天自動從 Notion 同步，只要在 GitHub 儲存庫的 **Settings → Secrets → Actions** 新增 `NOTION_API_KEY`，即可透過 `.github/workflows/sync-notion.yml` 每日自動或手動一鍵同步並觸發 Vercel 自動更新！
