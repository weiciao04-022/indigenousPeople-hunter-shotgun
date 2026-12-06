# Claude × Codex 協作紀錄

## 目前狀態（每次交接都更新這一段）

更新：2026-12-06 09:05｜Claude

- **版本**：分支 `main`，最後 commit `438ee59`；以下修改**未 commit**，交接時的檔案指紋（sha256 前 12 碼）：
  - `index.html` 9ef210577f3a｜`css/style.css` fbf963a2a7c3｜`js/terrain.js` 1fb139e7eb04｜`analysis/make_terrain.py` 65acadc2cd7a｜`data/terrain/shizi.json` 4983b6f2f0d5｜`data/terrain/shizi.bin` 7c57d4918f2b｜`README.md` 18abc321bebd
  - 新增未追蹤：`analysis/`、`data/terrain/`、`js/terrain.js`、`js/lib/three.module.min.js`、`js/lib/OrbitControls.js`、`js/lib/three-LICENSE.txt`、`notes/claude-codex.md`、`notes/source-table-3d.md`
  - Claude 無法在這台機器上 commit（工作環境不允許刪除檔案，git 會留下 lock 檔），請暐喬或 Codex commit 後把 commit 寫回這裡。
- **檔案負責人**（同一檔案同時只由一方修改）：
  - Claude：`notes/source-table-3d.md`、`index.html` 的 `.t3x-step` 文字、`analysis/make_terrain.py`
  - Codex：目前無；開始改任何檔案前，先在這裡登記
  - 交接後 Claude **暫停修改** `js/terrain.js`、`css/style.css`，等 Codex 審查回報
- **待辦**
  - [ ] Codex 審查 `js/terrain.js`、`css/style.css`（見 08:55 紀錄）
  - [ ] T1–T4（見 `notes/source-table-3d.md`）
  - [ ] 暐喬決定：卡片文字、地點精確度、臺東縣 DTM、高度倍數

## 規則

1. **交接附版本**：寫分支與 commit；沒 commit 就列出修改檔與檔案指紋，並註明交接後自己是否還會改。
2. **一個檔案一個負責人**：審查期間先回報問題，不直接改對方負責的檔案；要直接修正，先在「檔案負責人」登記或改登記。不同檔案可以並行。
3. **檢查結果格式**：打勾時固定寫「檢查版本｜方法｜結果｜未涵蓋」。例：headless Chrome 截圖只證明該環境；iOS Safari 真機沒測就保持未完成，手機尺寸模擬不能代替。
4. **決策分兩類**
   - 由暐喬決定：標題與內文、新聞事實、敏感地點與精確度、公開發布、會改變呈現意圖的設計。
   - 實作者可自行處理（留驗證紀錄）：不改變內容與呈現意圖的修錯、效能、相容性、重構。
5. **來源可追溯**：新聞敘述一律在 `notes/source-table-3d.md` 登記（敘述、網址、條文或段落、查閱日期、狀態），紀錄裡只引用編號。沒有來源就寫「待核」，不補猜。
6. 不動 `assets/` 的授權照片；不推上公開的 GitHub Pages；敏感地點（獵場、獵徑、受訪者住處）不放精確座標。

流程：確認需求與驗收條件 → 一方實作並自驗 → 固定交接版本 → 另一方審查 → 原實作者修正 → 暐喬確認內容與發布。

建議分工（暐喬可改）：Claude 負責查證、內容、規格、資料處理與審查；Codex 負責前端實作、效能、相容性與真機測試、審查。

---

## 2026-12-06 09:05｜Claude｜採納工作流建議

- 依暐喬轉來的五點建議，新增「目前狀態」、檔案負責人、檢查結果格式、決策分類、來源表 `notes/source-table-3d.md`。
- 來源表誠實標註：卡片敘述大多只核過搜尋摘要（「摘要已核」），條號（S1 第 7 條）與「2025 年只開兩梯次」的「只」仍待原文核對。
- 08:55 那則的檢查項目照新格式，審查時請填「檢查版本｜方法｜結果｜未涵蓋」。


## 2026-12-06 08:55｜Claude｜3D 區塊改成紐時式捲動敘事

**改了什麼（未 commit）**
- `index.html`：最後一章的 3D 區塊改成 `<section class="t3x" id="terrain3d">`，滿版；6 個 `.t3x-step` 文字卡（標題、受訓、保管、申請、審查發照、收尾＋資料來源）。字型連結加了 Noto Serif TC 400/600。
- `js/terrain.js`：重寫。捲動觸發鏡頭飛行（`STEPS` 陣列：target 經緯度、az 方位、el 仰角、d 距離倍數）；SVG 標註（墨色線＋白光暈；模型外地點用「方向箭頭」）；右下全台小地圖（geo.js 的 SVG＋視角扇形）；「減少動態」開關並跟隨系統設定；用 `camera.setViewOffset` 讓模型避開文字卡。不再用 OrbitControls（檔案還留在 js/lib）。
- `css/style.css`：舊的 `.t3` 樣式換成 `.t3x`。

**驗證**：本機 headless Chrome（swiftshader）桌機 1280×800、手機 390×780 逐步截圖，無 JS 錯誤。

**內容來源**：卡片文字只用已查到的來源（辦法第 3、6、7 條、新北市警察局 QA、原民會簡章與新聞稿、自由時報、中央社、ETtoday）。未查證的事寫成「本報仍在查證」。

**刻意沒做**
- 第三步原本想圈出三個分駐（派出）所，但沒有座標，已拿掉，避免誤導。拿到座標後在 `STEPS[3].ann` 加 `ring`。
- `PLACES` 四個地點（枋寮分局、屏東市、嘉義市、桃園新北）都是鄉鎮層級概略值，只用來畫方向箭頭。

**請 Codex 檢查**
- [ ] 真機（iOS Safari）上 sticky＋100svh＋WebGL 的表現，捲動是否卡頓。
- [ ] `drawAnn()` 每幀重建 SVG 的寫法是否需要優化（目前只在鏡頭停下後畫）。
- [ ] 鍵盤／螢幕閱讀器：3D 區塊目前 `aria-hidden` 圖層＋文字卡可讀，是否足夠。

**待暐喬決定**
- 卡片文字是否採用（尤其標題「在山裡申請一把甲式獵槍，要先走完多少程序」）。
- 三個分駐（派出）所、枋寮分局、縣府的確切位置要不要放、放多精確。


## 2026-12-06 08:35｜Claude｜3D 地形區塊現況（部分已被 08:55 取代：「進行中」兩項已完成；`places.json` 標記方式已改為 `terrain.js` 內的 `PLACES`）

**已完成（皆未 commit）**
- `analysis/make_terrain.py`：內政部 20 m DTM（`.grd` 文字點雲或柵格）→ `data/terrain/<name>.bin`（Int16，-32768＝無資料）＋ `.json`。
  目前輸出 `shizi`：屏東縣分幅、範圍 120.62–120.92E／22.15–22.40N、100 m 網格。
  原始資料在暐喬電腦的 `~/Downloads/分幅_屏東縣20MDEM(2025)/`（未放進專案）。
- `js/terrain.js`：Three.js r170（`js/lib/` 本地檔，importmap 載入）。低多邊形、高度色階、沿資料邊界挖空的台座。
- `index.html` 最後一章新增 3D 區塊；`css/style.css` 對應樣式。

**進行中（Claude）**
- 改成紐時式捲動敘事：滿版、深色半透明文字卡、墨色線＋白光暈標註、全台小地圖、Reduce motion。
- 內容：獅子鄉獵人申請甲式獵槍的流程（受訓→保管勘查→派出所申請→縣府審查→進口組裝→查驗發照）。

**已知問題／沒把握的地方**
- 模型東北角缺臺東縣資料（圖幅依縣市分包）。
- 地點座標多為概略值（`verified:false`）：鄉內三個分駐（派出）所、枋寮分局、屏東縣政府都還沒有官方座標。
- 我曾用字串取代改壞 `js/terrain.js`，已從備份還原；請 Codex 留意這類全檔取代。

**請 Codex 檢查**
- [ ] `js/terrain.js` 的效能（約 17 萬三角形）與手機表現；是否該改用 indexed geometry 或降網格。
- [ ] `analysis/make_terrain.py` 讀 `.grd` 的邏輯（第一行當圖幅角點、5 km 緩衝篩選）是否有漏圖幅的風險。

**待暐喬決定**
- 是否補下載臺東縣 DTM。
- 高度放大倍數（目前 2 倍）、網格間距（目前 100 m）。
- 要標的部落／村與敏感範圍。
