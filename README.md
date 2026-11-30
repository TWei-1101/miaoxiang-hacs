# 喵享家 Home Assistant 整合（實驗版 0.2.0）

由使用者提供的中國版 APK 及平台官方國際版 `maoxga pet` 1.2.0 分析而來。目前實作 App Token 匯入、v5 簽章協商、家庭與設備清單，以及產品 982443e6 的 17 個唯讀狀態實體。已使用使用者自己的國際版帳號成功驗證家庭清單、設備清單與設備資訊 API；Home Assistant 2026.11.3 實際設定流程、17 個實體載入及卸載已通過；飲水機實體控制尚未實作。

目標設備：**喵享家寵物飲水機 Wi-Fi 版**，已讀出產品 ID `982443e6`、韌體 `1.0.34`，帳號使用美國資料中心。目前可讀電量、水溫、淨水桶狀態、污水桶滿水、飲水盤、外部電源、換水狀態與次數、UV／AI 換水／指示燈／勿擾狀態、加熱模式與錯誤狀態。沒有精確水位百分比或飲水量；這些欄位不能由水桶警報推算。尚未提供換水、加熱或指示燈控制。v5 簽章已確認適用於這個帳號的原生設備清單端點。

## 安裝與設定

1. 手動安裝：把 `custom_components/miaoxiang` 複製到 Home Assistant 的 `/config/custom_components/miaoxiang`，重新啟動。
2. 設定 → 裝置與服務 → 新增整合 → 搜尋 Miaoxiang。
3. 選擇 App 帳號所屬資料中心（cn/us/eu），在本機設定頁輸入你自己的 `token` 與 `customer` 請求標頭。國際版預設 `us`、`customer=miaoxiang_app`。這次模擬器擷取的帳號設定已保存在本機 `.private/session.json`，可在本機查看並輸入 Home Assistant，請勿公開或放進安裝包。其他帳號仍需從自己的 App 會話取得 Token，無法只靠 APK 取得。
4. 設定流程會實際驗證家庭與設備清單。成功才建立設定；Token 過期會要求重新驗證。

Token 會儲存在 Home Assistant 的設定項目中，請保護其設定檔與備份。不要將 Token、簽章密鑰或未清理的 HAR 上傳至 GitHub 或聊天。不要使用 APK 中殘留的測試憑證。

## HACS 發布準備

儲存庫：https://github.com/TWei-1101/miaoxiang-hacs

在 HACS → 自訂儲存庫加入上述網址，類別選 Integration，下載後重新啟動 Home Assistant。目前是實驗性唯讀版本，尚未通過 HACS／hassfest 自動驗證，也未提交 HACS 預設清單。

官方要求：https://hacs.dev/docs/publish/integration/

## 本機檢查

`python -B -m unittest discover -s tests -v`

公開簽章協商測試（會連線中國資料中心，不讀取帳號、不操作設備）：

`python -B tools/probe.py`

測試需要 Python 與 cryptography；實際整合使用 Home Assistant 內建的 aiohttp、cryptography 及 voluptuous。已在隔離環境安裝 Home Assistant 2026.11.3，使用自己的會話完成實際設定流程、17 個狀態實體與卸載驗證。重現指令：`python -X utf8 -B tools/check_homeassistant.py`（需要已安裝 HA 套件及本機 `.private/session.json`）。

詳細證據與限制見 [分析報告](analysis/REPORT.md)。

## 狀態更新方式

每 5 分鐘讀取一次家庭與設備清單。對在線的 982443e6 飲水機，使用 App 自己的 `/mobile/dev/properties/queryReportLogs` 讀取 15 個屬性的最後一筆回報；每個屬性一個查詢，不會命令設備重新量測或操作馬達。各實體附帶 `report_timestamp`，表示該屬性的原始回報時間，不是 HA 查詢時間。

雲端欄位與 App 的 15 個對應值已逐一比對一致。布林紀錄為字串 true/false，已按產品定義轉換。缺少紀錄的實體不會用預設值冒充目前狀態；設備離線時物理狀態實體不可用，雲端連線實體顯示離線。

提供 7 個 sensor（含雲端名稱）及 10 個 binary_sensor。UV、AI 換水與指示燈實體只顯示功能是否啟用，不是即時殺菌／出水的運轉證據。換水次數的重設規則未確認，因此不作累積統計。
