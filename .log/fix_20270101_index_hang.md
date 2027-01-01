# 修復記錄總彙：hkprice index.html

## 2026-12-29 — 第一次診斷（卡住問題）
### 問題
index.html 開啟後顯示「所有線上代理通道均無法連線」，數據庫總計 0 件貨品。

### 根因
1. 瀏覽器喺 file:// 協議下直接 fetch 消委會端點會被 CORS 政策阻擋；CORS proxy（allorigins / corsproxy.io）喺本地環境亦唔可靠。
2. 第3段有一條完全錯誤嘅通道 `"https://" + "https://codetabs.com" + enc`（雙重 scheme，永遠失敗）。
3. 原本冇任何本機 fallback：網路一失敗就係死路一條。

## 2027-01-01 — 正式修復（三層 fallback）
### 根因確認
實測證明你部機嘅网络係通嘅（curl 成功抓到 2,751,219 bytes 嘅 pricewatch.json，HTTP 200）。
卡住嘅真正原因係瀏覽器層面：file:// 頁面 fetch 跨網域資料被 CORS 封鎖。

### 修復方案（跟返核心鐵則：動態抓取、零寫死、線上優先＋本機快照備援）
1. **scripts/fetch_data.py**（純標準庫）：由消委會官方端點動態抓取，產出 data.js（window.OPW_DATA）同 data.json；網路失敗時保留舊快照。
2. **index.html**：加入 `<script src="data.js"></script>`、刪除壞通道、新增 normalizeLocalProducts / loadLocalSnapshot、三層 fallback（線上 JSON → 線上 CSV → 本機快照）。

### 實測結果
- scripts/fetch_data.py 成功抓取 2,769 件貨品（data.js 927KB）
- 商戶代碼同 STORE_META 完全吻合，另有 CITYSUPER 以原代碼顯示

## 2027-01-01 — index.html 被意外刪除，完整重建
以 replace_file 完整重建 index.html，包含所有已修復內容。建議定期 git commit 避免再次遺失。

## 2027-01-01 — 新增滾動加載（infinite scroll）
### 需求
原本只显示前 60 項，用戶要求向下滾動繼續加載或換頁。

### 實現
- 新增 PAGE_SIZE = 60 同 displayLimit 狀態變數
- renderProducts 改為 slice(0, shownCount)，動態更新「顯示前 N 項」提示（shown-hint span）
- 雙重加載機制：
  1. IntersectionObserver 監聽 scroll-sentinel，滾動到底部自動加載下一頁（rootMargin 400px 預加載）
  2. 「加載更多貨品」按鈕（顯示剩餘數量），做後備
- 搜尋、分類切換、換數據庫時重置 displayLimit = PAGE_SIZE

## 日常使用
- 更新數據：行 `python scripts/fetch_data.py`
- 就算完全斷線，開 index.html 都會即時載入 data.js 快照，唔會再卡住

## 修改檔案清單（累積）
- index.html（重建＋滾動加載功能）
- scripts/fetch_data.py（官方數據動態抓取腳本）
- data.js / data.json（由腳本自動產生嘅快照，勿手動編輯）