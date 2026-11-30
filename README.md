# 喵享家 Home Assistant 整合（實驗版 0.4.0）

喵享家／maoxga pet Wi-Fi 寵物飲水機的 Home Assistant 自訂整合。支援產品 `982443e6`，實測韌體 `1.0.34`、國際版 App 1.2.0、美國資料中心。共 23 個實體：17 個狀態實體與 6 個控制實體。

## 控制

- 指示燈、UV 殺菌、AI 換水、進水勿擾：4 個開關。
- 加熱模式：`off`、`28_c`、`35_c`。
- 立即換水按鈕：按下前重新讀取水桶、飲水盤與換水狀態；污水桶滿、淨水不足、飲水盤未安裝、正在換水或狀態未知時拒絕執行。

控制目前只支援已驗證的美國資料中心。HA 直接向官方雲端取得 WebSocket Token 並送出指令，執行時不需要手機或模擬器。設定變更等待設備回報；相同值的指令等待相符的設備確認。立即換水等待設備回報「正在換水」。雲端排隊受理不當作設備完成，逾時不自動重送，請先檢查實際狀態。

## 安裝與設定

1. HACS → 自訂儲存庫，加入 `https://github.com/TWei-1101/miaoxiang-hacs`，類別選 **Integration**，下載並重新啟動 HA。
2. 設定 → 裝置與服務 → 新增整合 → 搜尋 **Miaoxiang**。
3. 選擇 App 帳號所屬資料中心，輸入自己的 App Token 與 customer。國際版預設 `us`、`miaoxiang_app`。Token 過期時須重新匯入。

手動安裝可將 `custom_components/miaoxiang` 複製到 HA 的 `/config/custom_components/miaoxiang`，然後重新啟動。從 0.2.0 更新後，原設定會保留，新控制實體會自動出現。

目前尚未提供帳號／密碼登入。Token 屬於帳號憑證，儲存在 HA 設定項目內；請保護設定檔與備份，勿公開 Token、App 日誌、封包或簽章密鑰。儲存庫不包含 APK、抽取的 App 程式或個人憑證。

## 狀態

美國資料中心使用長連線 WebSocket 接收設備即時推送，App 操作與設備回報可直接更新 HA；本次指示燈外部控制實測約 2.3 秒反映，實際速度取決於設備與雲端回報。另保留每分鐘的家庭、設備與最新屬性查詢作為備援；推送不會延後備援查詢。斷線自動重連，HA 卸載時關閉連線。不會因同步狀態而命令設備量測或操作馬達。提供電量、水溫、淨水桶狀態、污水桶滿水、飲水盤安裝／缺水、外部電源、換水狀態與次數、UV／AI 換水／指示燈／勿擾設定、加熱模式、錯誤狀態與連線。

雲端提供有效時間戳時，實體附帶 `report_timestamp`；最新屬性端點回傳 `0` 時顯示空值，不把它當作有效時間。缺少資料不會冒充正常值；設備離線時物理狀態及控制不可用。UV 開啟表示功能設定，不能當作即時殺菌證據。設備沒有提供精確水位百分比或飲水量，不能由警報推算。

## 驗證與限制

25 項離線測試通過。Home Assistant 2026.11.3 實際設定流程、23 個實體及卸載通過；HA 指示燈服務已實際切換並恢復原狀。其他設定的同值指令收到設備確認，但未改變加熱溫度。實體換水測試結果見 [VERIFICATION.md](VERIFICATION.md)。

已通過官方 HACS Action 與 hassfest 自動驗證（2026-11-30）；未加入 HACS 預設清單，請使用自訂儲存庫。CN／EU 帳號保留狀態讀取，不建立控制實體。這是非官方實驗整合。

## 開發驗證

```sh
python -B -m unittest discover -s tests -v
```

測試需 `cryptography`、`aiohttp`。實際 HA 執行環境另需 HA 的依賴。`tools/check_homeassistant.py` 在隔離設定目錄驗證載入；需自行準備本機 `.private/session.json`。只有明確設定 `MIAOXIANG_TEST_CONTROL=1` 才測試實體指示燈；`MIAOXIANG_TEST_WATER_CHANGE=1` 會實際執行一次換水，預設不執行。

詳細分析見 [analysis/REPORT.md](analysis/REPORT.md)。

## HACS 加入位置

請在 HA 左側 **HACS → 右上角 ⋮ → 自訂儲存庫** 加入 `https://github.com/TWei-1101/miaoxiang-hacs`，類型選 **Integration（整合）**。這個網址屬於 HACS 整合，不能加在 HA 附加元件商店的儲存庫管理中。

[官方 HACS／hassfest 成功驗證紀錄](https://github.com/TWei-1101/miaoxiang-hacs/actions/runs/46378494861)。若加入仍失敗，請提供完整錯誤文字以區分網址／類型、GitHub 存取、版本限制或已存在的儲存庫。
