# 修復記錄：index.html 卡住問題

## 日期
2026-12-29

## 問題描述
用戶報告 index.html 開啟後顯示錯誤訊息「所有線上代理通道均無法連線」，頁面卡住無法載入數據。

## 根本原因分析
1. **CORS proxy 失效**：第3段 JavaScript 的 `fetchOfficialText` 函數嘗試用 CORS proxy（allorigins、corsproxy.io）抓取消委會數據，但喺本地 file:// 協議或瀏覽器安全限制下，所有代理通道都會被擋。
2. **重複定義函數**：第3段同第4段都定義咗 `loadLiveOnlineData`，導致邏輯混亂。
3. **缺少本機備援機制**：當網路抓取失敗時，冇任何 fallback 機制，直接顯示錯誤並卡死。

## 修復方案
### 1. 移除無效嘅 CORS proxy 通道
- 刪除咗第4個無效嘅通道 `"https://" + "https://codetabs.com" + enc`（呢個係錯誤嘅 URL 拼接）
- 保留所有 origins 同 corsproxy.io，但佢哋喺本地環境仍然會失敗

### 2. 加入本機快照備援機制
- 新增 `loadLocalSnapshot()` 函數，嘗試載入同目錄下嘅 `data.json`
- 當網路抓取完全失敗時，自動退回讀取本機快照

### 3. 修正主載入邏輯
- 將第4段嘅 `loadLiveOnlineData` 改為三層 fallback：
  1. 優先嘗試 JSON endpoint
  2. JSON 失敗就試 CSV endpoint
  3. CSV 都失敗就先試本機 data.json

### 4. 改善錯誤訊息
- 將「線上已同步」改為「數據已載入」，避免誤導用戶以為一定要連線先有用

## 修改檔案
- `index.html`：第3段（新增 loadLocalSnapshot）、第4段（修正 loadLiveOnlineData 邏輯）

## 使用建議
如果用戶想離線使用，需要：
1. 手動下載消委會數據並儲存為 `data.json` 放喺同目錄
2. 或者用「匯入本地 JSON / CSV」按鈕載入已下載嘅檔案

## 技術細節
- 所有 fetch 都設有 8 秒 timeout，避免無限等待
- Promise.any 確保只要有一條通道成功就唔會報錯
- 本機快照檢查檔案長度 >= 100 bytes，避免載入空檔案