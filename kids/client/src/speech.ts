import * as Speech from "expo-speech";

/**
 * TTS 适配层。语速刻意放慢（0.85），因为 3-6 岁需要更长的声音切分时间。
 * 生产建议：
 * - 使用预生成的高质量音频（避免系统 TTS 音色不一致）；
 * - 跟读评分接入云端音素评测（Azure Pronunciation Assessment / 讯飞），
 *   客户端只上传短音频，不落库原始录音。
 */
export function speak(text: string, accent = "en-US", rate = 0.85) {
  if (!text) return;
  Speech.stop();
  Speech.speak(text, { language: accent, rate, pitch: 1.05 });
}

export function stopSpeaking() {
  Speech.stop();
}
