# 喵享家 APK 分析

## 輸入與可重現證據

來源：使用者提供的 cn.com.smartpet.miaoxiang.apk，228008515 bytes。SHA-256 見本機 apk_inventory.json。分析未執行 APK，未使用任何內嵌帳號、Token 或私人資料。

Android 主 DEX 很小，assets 含 baiduprotect*.jar 加密資料，表示主程式有保護。常規 JADX 無法直接還原完整登入與控制流程。可讀部分包括兩套 uni-app 資源、家庭設定與場景的 React Native bundle。子模組 manifest 的 1.1.9 是子模組版本，不能當作 Android APK 主版號。

## 已確認的靜態內容

- 中國：https://api-cn.uascent-iot.com
- 美國：https://api-us.marsgate.com
- 歐洲：https://api-eu.marsgate.com
- 公開簽章流程：POST /user/go/app/sign/system/time、findPublicKey、generateKeyPair。
- 使用 1024-bit RSA 客戶端金鑰（匹配 App）、PKCS#1 v1.5 加解密；generateKeyPair 送出 clientPublicKey 與以平台公鑰加密的隨機 value，回傳加密的 clientId/secret/有效時間。
- 請求簽章：JSON UTF-8 緊湊編碼的 SHA-256 hex → 固定欄位順序字串 → HMAC-SHA1（不是 SHA-256）→ Base64 → encodeURIComponent。
- timestamp 為校正伺服器時間後的秒數，random 為 32 個 hex 字元。標頭含 apiVersion=5.0、uid、timestamp、random、sig、token、customer。30030/30031 會觸發時間／密鑰重新協商重試。
- 家庭清單：POST /mobile/family/familyList。
- 設備清單：POST /mobile/userDevice/getDeviceList，參數 familyId。
- 設備資訊：POST /mobile/userDevice/getDeviceInfo，RN 呼叫參數是 id（不是 deviceId）。尚未接入以免混淆識別碼。
- RN post 包裝將 requestType='1' 交給原生 _apiRNRequest；它是 bridge 提示，不能據此認定 HTTP body 也包含 requestType。
- RN 成功碼為 0，code=34 會清除登入狀態。

定位：本機 0_app-service.js 搜尋 `function C(e,t)`、`app_sign_time_diff`、`function P()`、`047d`；2_index.android.bundle 搜尋 `e.default={h5Url:`、`e.getFamilyDevices=function`、`_apiRNRequest`。原始解包資源僅供本機研究，已排除 Git 追蹤。

## 重要未確認項目

v5 簽章流程來自付款子模組；設備清單是另一個原生 bridge 發出的請求。兩者共用主機不等於已證明共用同一驗證細節。因此整合以實驗版標示，不宣稱已能登入或操作實機。

缺少：主 App 密碼／驗證碼登入、Token 更新協定、customer 真實租戶值、經使用者帳號驗證的回應樣本、各型號資料點與控制協定、線上狀態欄位語意、攝影機會話。

目前感測器只呈現設備名稱與 productId/familyId；available 表示清單更新與存在狀態，不能代表設備實際在線。未推測 online/state 欄位，也未提供危險或不可驗證的實體控制。

## 後續驗證

提供設備型號後，從使用者自己的會話取得去識別化的家庭清單、設備清單、狀態查詢及單次操作請求／回應。保留欄位名稱與型別，清除 token、sig、secret、電話、地址、ID 等個資值。依證據加入型號專屬資料點與實體，最後在 HA 實機驗證。

公開時間 API 已實測 HTTP 200/code 0。完整公開金鑰協商結果另見 VERIFICATION.md（若已產生）。帶帳號測試及實機測試尚未進行。

## 飲水機目標與 APK 主版本

使用者確認目標為喵享家寵物飲水機 Wi-Fi 版。從二進位 AndroidManifest.xml 的 string pool 與 manifest attribute 解析得到主 APK versionName=1.2.0、versionCode=44。現有可讀 JS 資源未找到飲水機專屬控制面板或可證實的資料點；需要登入後下載的面板／設備回應。不要把不同代數、Wi-Fi／Wi-Fi Pro／恆溫版混用。

已確認 GitHub 維護者 TWei-1101，預定 miaoxiang-hacs 倉庫尚未建立。

## 登入地區差異待確認

使用者回報模擬器登入時無法選擇「中國台灣」。Google Play 官方另有同廠商 maoxga pet，套件 com.smartpet.miaoxiangjia.international（https://play.google.com/store/apps/details?id=com.smartpet.miaoxiangjia.international）。本次提供的 APK 套件為 cn.com.smartpet.miaoxiang，兩者不同。這是版本／通路差異的證據，但尚不能斷言缺少台灣選項必然由版本造成，也未確認國際版支援該帳號。下一步需確認原手機的 App 來源或國家選擇畫面。未更改帳號地區、重新註冊或重新綁定設備。

## 國際版安裝確認

使用者指定改用國際版。已由 cloud.marsgate.com 官方下載頁使用的 getHighVersionInfo 取得 APK 下載位址，同份回應的 Google Play 連結指向 com.smartpet.miaoxiangjia.international。從 files.marsgate.com 下載後核對大小為 207372753 bytes，SHA-256 d4301d5a3e7601abb75a26c552e5c289e4f021ae1e0a2a021a9298d6cebb2154。二進位 Manifest 確認套件 com.smartpet.miaoxiangjia.international、versionName 1.2.0、versionCode 44。雷電 ADB 安裝回覆 Success，啟動 intent 已送出。原中國版保留。尚未由使用者確認台灣選項、登入或飲水機清單。

## 實帳號雲端驗證成功

使用者明確要求由代理自行開啟雷電 ROOT。使用官方 ldconsole modify --root 1 並重啟後，已驗證 su uid=0。只讀取國際版自己的 MMKV 快取，二進位內容以 base64 傳輸避免 su 的 CRLF 轉換；原始與解碼結果只存放 .private。以快取的使用者 token、官方租戶 miaoxiang_app 與 api-us.marsgate.com 執行 v5 簽章，家庭清單、設備清單、設備資訊皆成功。雲端有一台 Wi-Fi 飲水機，公開產品 ID 982443e6，韌體 1.0.34。這證實 v5 簽章可以用於原生設備端點，而非僅付款子模組。Token 沒有寫入程式碼、報告或安裝包。

設備清單 metaList/metaMap 為 null；本機 home_deviceList 只有 powerSwitch 空物件。getCloudTimerMeteData 回傳空陣列。deviceInfo 的 drinkWaterVolume=1500 尚未確認語意，不應直接視為水位或今日飲水量。

ROOT 開啟後，ActivityManager 記錄國際版主程序持續死亡／重建；未取得 Java crash stack，不能斷言是哪個檢查造成。已使用官方 ldconsole 關回 ROOT 並重啟，保存帳號資料並準備重新驗證 App 穩定性。

## 飲水機面板與狀態整合 v0.2.0

使用者授權代理自行操作模擬器。Windows Computer Use 可取得視窗，但畫面擷取連續逾時，已改用 Android 原生 ADB 與本 App 自己開放的 WebView 除錯端點，非改讀其他 Windows 視窗。已成功進入與檢視飲水機設定頁，沒有觸發設備重啟或切換指示燈。

面板在本 App files/aws/app_rn/ppanel_982443e6_uagw_control/bundle/index.html，由 Debugger.getScriptSource 讀得已載入程式。以原有只讀 bridge uagw_getDeviceIdInfo/uagw_getDeviceInfo 取得本機產品定義與屬性快取，確認 36 個產品資料點。來源與原始會話只保存在 .private，不分發。

已確認獨立雲端 POST /mobile/dev/properties/queryReportLogs 支援 deviceId/productId/key/limit/offset。讀取 15 個屬性各最新一筆，與 App 面板的對應值全部一致。雲端布林值是字串 true/false，原生面板是整數 1/0，已明確轉換。key 省略時回傳空陣列，因此沒有假設能一次取得所有狀態。

實作電量、水溫、淨水桶四態（0正常、1出水兩次、2缺水、3即將缺水）、污水滿水、飲水盤安裝／缺水、外部電源、換水中／次數、UV／AI換水／指示燈／進水勿擾啟用狀態、加熱模式（0關、1=28C、2=35C）與錯誤狀態。共 17 個實體，5 分鐘輪詢。屬性回報時間保留，不將查詢時間冒充量測時間；未回報或無效值不產生假數據，離線時物理狀態實體不可用。

16 項離線測試通過；真實 Home Assistant 2026.11.3 已驗證設定流程、17 個有效狀態實體及卸載。原生控制 bridge 已知使用 productId/deviceId/properties，但其獨立 HTTP/WebSocket 傳輸尚未確認，因此尚未發布控制實體。未假設 clean_water_tank_state 或 drinkWaterVolume 是精確水位／飲水量。


## 0.3.0 控制協定更新

已從本機 App 診斷確認：POST `/user/token/websocketToken` 取得短期憑證，以公開的應用識別 `client-id` 區別 App；美國 WebSocket 位於 `wss://ws-us.marsgate.com:50804/messaging/{隨機連線識別}`，Token 使用查詢參數 `:X_Access_Token`。訂閱 `/device/{productId}/{deviceId}/**`，向 `/device-message-sender/{productId}/{deviceId}` 傳送 `type=sub`、`parameter.messageType=WRITE_PROPERTY`、`parameter.properties`。

排隊回覆 `REQUEST_HANDLING` 與設備回覆 `WRITE_PROPERTY_REPLY` 不同。變更值必須收到相符設備的 `REPORT_PROPERTY`；同值操作則接受相符 messageId 的設備回覆。立即換水是 `now_huanshui=1` 的瞬時命令，其持久狀態應以 `state_huanshui` 判斷，不假設最新屬性會包含命令欄位。

`/mobile/userDevice/properties/latest` 可一次取得完整最新屬性，每筆包含 deviceId/property/value/timestamp。0.3.0 已採此端點，每分鐘輪詢，取代 15 次逐欄歷史查詢。控制後立即使用設備回報更新 HA。最新清單時間戳為 0 時視為未知，後續新查詢仍可更新狀態，避免狀態永久停留在先前控制值。

公開來源只包含原創協定實作與說明，不包含 App 資源、診斷日誌、個人識別或憑證。
