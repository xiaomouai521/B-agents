# 星芽英语 · React Native 客户端

与 `kids/h5` 共用同一套 `/api/v1` 契约，是同一产品的原生封装（TTS、录音、推送、离线缓存更完整）。

## 运行

```bash
cd kids/client
npm install
# 指向你的后端（真机不能用 localhost，请换成电脑局域网 IP）
EXPO_PUBLIC_API_BASE=http://192.168.1.10:8080/api/v1 npm start
```

`app.json` 的 `extra.apiBase` 与 `EXPO_PUBLIC_API_BASE` 二选一即可，后者优先级更高。

## 结构

| 文件 | 职责 |
|---|---|
| `App.tsx` | 会话引导、底部 Tab、进入课节的状态机 |
| `src/api.ts` | 类型化 API 客户端 + AsyncStorage 会话持久化 |
| `src/theme.ts` | 与 H5 对齐的语义令牌 |
| `src/components.tsx` | Card / Button / Pill / ProgressBar |
| `src/speech.ts` | expo-speech TTS 适配（语速 0.85） |
| `src/screens/*` | 引导、今日、课节、花园、导师、家长 |

## 与 H5 的差异（刻意的）

1. **TTS 用系统语音**：H5 用 Web Speech API，音色随浏览器变化；原生端可用预生成音频替换 `speech.ts`。
2. **跟读评分**：参考实现用键盘输入模拟；正式版接 `expo-av` 录音 + 云端音素评测（只上传短音频，不落库）。
3. **离线**：可在 `api.ts` 增加请求缓存层，把当日课节写入 SQLite，实现地铁/飞机场景。

## 下一步

- 接 `expo-notifications`，只在孩子设定的意图时间前 15 分钟发一条温和提醒（不制造焦虑，不连续补发）。
- 接 `expo-av` + 云端发音评测，替换键盘降级路径。
- 家长端做成独立 PIN 守护页（当前为同 App 内验证）。
