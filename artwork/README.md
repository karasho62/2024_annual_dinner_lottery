# 飯糰司儀角色製作

主倉庫和 `langcore-live2d-studio` 放在同一個父目錄，兩者都使用同一版的提交。Studio 已包含運行用的二維角色、三維 GLB、動作資料及精繪圖集。預覽時在 Studio 目錄安裝鎖定依賴並運行 `npm run dev`，在首頁網址加入 `?renderer=2d&appearance=painted`。經典二維使用 `?renderer=2d`，三維使用 `?renderer=3d`。

## F26H 精繪圖集

`painted/painted.lock.json` 記錄 71 個輸入檔的位元組數與 SHA-256。原始參考圖、提示記錄、未加工分件和過程檔由製作端保管。使用已發佈的圖集無需這些檔案。

重新製作時，從配對的 F26H 工程備份取出 `artwork/painted` 下的 `generated`、`references` 和 `plates` 三個目錄，原樣放回 `painted`。不要轉換文字換行。進入 `artwork/painted`，使用 Node.js 24 和 npm 執行下列命令。最後一行的兩個位置請使用全新目錄，以免覆寫現有圖集。

```powershell
npm ci --ignore-scripts
npm run verify
npm test
node build.mjs --locked --layers ../../../rebuild-layers --out ../../../rebuild-atlas
```

驗證器檢查 172 個圖塊、兩張圖集、透明度、裁切區域和版本。請保留原封存清單供比對。

## F26H 動態 GIF 動作參考庫（05_Motion_GIF_Refs）

本動作參考庫定位為方案 B 動作編排擴充與手型替換母庫，收錄 `H01–H24`（含 `H09B`，25 個）、`A01–A24`（含 `A21-L`／`A21-R`，25 個）、`P01–P15`（15 個）共 **65 個原始 GIF**（統一 `640×360`、30 幀、`100 ms/幀`、10 FPS、原始總體積 `132,312,053` 位元組／`126.18 MiB`），並附下列配套：

- `polished/`：4 份去首幀跳變裁幀版（`H08_trim.gif` `f1..29`、`H09_trim.gif` `f4..29`、`H09B_trim.gif` `f3..29`、`H12_trim.gif` `f1..29`）、2 份左右手鏡像對齊版（`A24_flip.gif`、`P09_flip.gif`）、3 張全量關鍵幀總覽拼圖（`overview_{H,A,P}_series.png`）及 `POLISH_MANIFEST.json`。
- `meta/`：`FINAL_QA_REPORT.md`、`manifest.json`、`ALL_PROMPTS_CLEAN.md`、`onigiri_triangle_ref.jpg`。
- `20261222.txt`：原始動作庫規格與母提示詞文件。

本機還原路徑為 `artwork/painted/references/GIF/`（對應將歸檔包內 `raw/*.gif` 放回 `GIF/`、`20261222.txt` 放回 `GIF/`、`polished/*` 放回 `GIF/_polished/`、`meta/*` 放回 `GIF/_meta/`）。此目錄已由 `artwork/painted/.gitignore` 忽略，**不會提交至 Git**，亦不屬於 `painted.lock.json` 的 71 個封存輸入，不改動 172 個圖塊契約。

- 雲端歸檔檔名：`Onigiri_MC_F26H_05_Motion_GIF_Refs.zip`（解壓根目錄 `Onigiri_MC_F26H_05_Motion_GIF_Refs/`，含 `README.txt` 與逐檔 `SHA256SUMS.txt`）
- 歸檔包大小：`156,453,937` 位元組（`149.21 MiB`）
- SHA-256：`8f661a0b305ad35d8f9471c4069a2cee993a5183c788f8826c8ee340b0f6a950`

## 歷史製作工具

- `arm-repaint-v25-iso/build_v25_iso_arms.py` 是 v2.3 的分件製作腳本。重建時，將腳本複製到隔離工程的 `artifacts/arm-repaint-v25-iso` 下，配合原始藍幕素材和 v2.2 回退包使用。
- v2.4 可以只用兩個倉庫的檔案驗證。在主倉庫安裝 `scripts/requirements-rig-v24.txt` 所列依賴後，執行 `python scripts/build_onigiri_mc_rig.py --profile v2.4 --verify ../langcore-live2d-studio`。
- `../blender/onigiri_v25/scripts` 收錄三維角色建模、綁定、道具、動作和匯出腳本。原始 .blend 工程及版本備份另存於製作檔。使用 Blender 時，請在隔離副本內工作。
- `rehearsal` 收錄 F26H 離線試演、錄製和驗收頁的來源檔。這批工具依賴當時的本機目錄、影格、封存清單和合成語音環境。請先檢查輸入、輸出和相對路徑，並在獨立排練環境操作。
