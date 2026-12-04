import React, { useRef, useState } from "react";
import { KeyboardAvoidingView, Platform, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { api, Me } from "../api";
import { Button, Card } from "../components";
import { speak } from "../speech";
import { theme } from "../theme";

const c = theme.color;
type Msg = { role: "child" | "tutor"; en: string; zh?: string };

const CHIPS = ["Tell me a story", "Let's play a game", "What does apple mean?", "I like dinosaurs"];

export default function Chat({ me }: { me: Me }) {
  const [messages, setMessages] = useState<Msg[]>([
    {
      role: "tutor",
      en: `Hi ${me.child.name}! I'm Sprout. What made you smile today?`,
      zh: "我是小芽。今天有什么让你开心的事吗？用中文说也可以，我教你怎么用英语说。",
    },
  ]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const scroll = useRef<ScrollView>(null);

  async function send(message: string) {
    if (!message.trim() || busy) return;
    setMessages((m) => [...m, { role: "child", en: message }]);
    setText("");
    setBusy(true);
    try {
      const res = await api.chat(message);
      setMessages((m) => [...m, { role: "tutor", en: res.reply, zh: res.reply_zh }]);
      speak(res.reply, me.child.level.accent);
    } catch (e: any) {
      // 402 = 配额用尽：不是故障，而是一次清楚的升级说明
      const zh = e?.status === 402
        ? `今天的话语额度用完啦。${e?.payload?.hint || "课程和复习不受影响。"}${e?.payload?.upgrade ? ` 升级 ${e.payload.upgrade.name} 后每天 ${e.payload.upgrade.limit} 轮。` : ""}`
        : undefined;
      setMessages((m) => [...m, { role: "tutor", en: e.message, zh }]);
    } finally {
      setBusy(false);
      setTimeout(() => scroll.current?.scrollToEnd({ animated: true }), 60);
    }
  }

  return (
    <KeyboardAvoidingView style={{ flex: 1, backgroundColor: c.cream }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
      <View style={styles.header}>
        <View>
          <Text style={{ color: c.muted, fontSize: 13 }}>Sprout 导师</Text>
          <Text style={{ fontSize: 22, fontWeight: "800", color: c.ink, marginTop: 2 }}>今天想聊什么？</Text>
        </View>
        <Text style={{ fontSize: 26 }}>🌱</Text>
      </View>

      <ScrollView ref={scroll} contentContainerStyle={styles.list} onContentSizeChange={() => scroll.current?.scrollToEnd({ animated: true })}>
        {messages.map((m, i) => (
          <View key={i} style={[styles.bubble, m.role === "tutor" ? styles.tutor : styles.child]}>
            <Text style={{ fontSize: m.role === "tutor" ? 16 : 15, lineHeight: 24, color: m.role === "tutor" ? c.ink : c.white }}>{m.en}</Text>
            {m.zh ? <Text style={styles.zh}>{m.zh}</Text> : null}
            {m.role === "tutor" ? (
              <Text style={styles.sayBtn} onPress={() => speak(m.en, me.child.level.accent)}>
                🔊 听一遍
              </Text>
            ) : null}
          </View>
        ))}
      </ScrollView>

      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8, paddingVertical: 8, paddingHorizontal: 16 }}>
        {CHIPS.map((chip) => (
          <Card key={chip} style={{ paddingHorizontal: 14, paddingVertical: 9, borderRadius: 999 }} >
            <Text style={{ fontSize: 13, color: c.ink2 }} onPress={() => send(chip)}>{chip}</Text>
          </Card>
        ))}
      </ScrollView>

      <View style={styles.composer}>
        <TextInput
          style={styles.input}
          value={text}
          onChangeText={setText}
          placeholder="说点什么…"
          placeholderTextColor={c.muted}
          onSubmitEditing={() => send(text)}
        />
        <Button label={busy ? "…" : "发送"} onPress={() => send(text)} disabled={busy} />
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", paddingHorizontal: 20, paddingTop: 16 },
  list: { padding: 16, gap: 10 },
  bubble: { maxWidth: "86%", paddingHorizontal: 15, paddingVertical: 12, borderRadius: 20 },
  tutor: { backgroundColor: c.white, borderWidth: 1, borderColor: c.line, borderBottomLeftRadius: 7 },
  child: { backgroundColor: c.leaf, alignSelf: "flex-end", borderBottomRightRadius: 7 },
  zh: { fontSize: 12, color: c.muted, marginTop: 6, lineHeight: 18 },
  sayBtn: { marginTop: 8, alignSelf: "flex-start", backgroundColor: c.skySoft, color: "#2B6F9E", fontSize: 12, fontWeight: "700", paddingHorizontal: 10, paddingVertical: 5, borderRadius: 99, overflow: "hidden" },
  composer: { flexDirection: "row", gap: 8, padding: 14, paddingBottom: 24, alignItems: "center" },
  input: { flex: 1, borderWidth: 1.5, borderColor: c.line, borderRadius: 999, paddingHorizontal: 16, paddingVertical: 13, fontSize: 15, backgroundColor: c.white, color: c.ink },
});
