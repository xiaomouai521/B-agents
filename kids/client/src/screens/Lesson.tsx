import React, { useEffect, useRef, useState } from "react";
import { ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { api, AnswerFeedback, Item, Lesson as LessonType, Me } from "../api";
import { Button, Card, Pill, ProgressBar } from "../components";
import { speak } from "../speech";
import { theme } from "../theme";

const c = theme.color;

const modeFor = (item: Item, age: number): "choice" | "type" | "speak" => {
  if (item.type === "phonics") return "speak";
  if (item.type === "sentence" || item.type === "dialogue") return age <= 5 ? "choice" : age <= 8 ? "speak" : "type";
  return "choice";
};

export default function Lesson({
  me,
  kind,
  onExit,
  onFinish,
}: {
  me: Me;
  kind: "lesson" | "review";
  onExit: () => void;
  onFinish: () => void;
}) {
  const [lesson, setLesson] = useState<LessonType | null>(null);
  const [idx, setIdx] = useState(0);
  const [feedback, setFeedback] = useState<AnswerFeedback | null>(null);
  const [typed, setTyped] = useState("");
  const [summary, setSummary] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const startedAt = useRef(Date.now());
  const itemStart = useRef(Date.now());

  useEffect(() => {
    api
      .startLesson(kind)
      .then((l) => {
        setLesson(l);
        startedAt.current = Date.now();
        itemStart.current = Date.now();
        if (l.items[0]) setTimeout(() => speak(l.items[0].answer, l.level.accent), 350);
      })
      .catch((e) => setError(e.message));
  }, [kind]);

  const item = lesson?.items[idx];
  const mode = item ? modeFor(item, me.child.age) : "choice";

  async function submit(response: string, m: string) {
    if (!lesson || !item) return;
    try {
      const fb = await api.answer(lesson.session_id, {
        item_id: item.id,
        response,
        mode: m,
        latency_ms: Date.now() - itemStart.current,
      });
      setFeedback(fb);
    } catch (e: any) {
      setError(e.message);
    }
  }

  async function next() {
    if (!lesson) return;
    if (idx + 1 >= lesson.items.length) {
      const minutes = Math.max(1, Math.round(((Date.now() - startedAt.current) / 60000) * 10) / 10);
      try {
        const done = await api.complete(lesson.session_id, minutes);
        setSummary(done);
      } catch (e: any) {
        setError(e.message);
      }
      return;
    }
    setIdx(idx + 1);
    setFeedback(null);
    setTyped("");
    itemStart.current = Date.now();
    const nxt = lesson.items[idx + 1];
    if (nxt) setTimeout(() => speak(nxt.answer, lesson.level.accent), 300);
  }

  if (error) {
    return (
      <View style={styles.center}>
        <Card>
          <Text style={{ color: c.ink, marginBottom: 12 }}>{error}</Text>
          <Button label="返回" onPress={onExit} />
        </Card>
      </View>
    );
  }

  if (summary) {
    return (
      <ScrollView style={{ backgroundColor: c.cream }} contentContainerStyle={styles.wrap}>
        <View style={{ alignItems: "center", marginTop: 20 }}>
          <Text style={{ fontSize: 54 }}>{summary.goal_done ? "🎉" : "🌱"}</Text>
          <Text style={styles.bigTitle}>{summary.goal_done ? "今天的目标达成了" : "这一节完成了"}</Text>
          <Text style={styles.sub}>{summary.streak_message}</Text>
        </View>
        <Card style={{ marginTop: 16 }}>
          <View style={{ flexDirection: "row", justifyContent: "space-between" }}>
            {[
              [`${summary.correct}/${summary.answered}`, "答对"],
              [`+${summary.xp_earned}`, "XP"],
              [`${summary.streak}🔥`, "连续天"],
            ].map(([v, l]) => (
              <View key={l} style={{ alignItems: "center", flex: 1 }}>
                <Text style={{ fontSize: 21, fontWeight: "800", color: c.ink }}>{v}</Text>
                <Text style={styles.tiny}>{l}</Text>
              </View>
            ))}
          </View>
        </Card>
        <Card style={{ marginTop: 14 }}>
          <Text style={styles.cardTitle}>今天我发现…</Text>
          <Text style={{ fontSize: 15, lineHeight: 24, color: c.ink }}>{summary.reflect_prompt.q}</Text>
          <Text style={styles.tiny}>{summary.reflect_prompt.en}</Text>
        </Card>
        <View style={{ flexDirection: "row", gap: 10, marginTop: 18 }}>
          <Button label="回今日" variant="ghost" onPress={onFinish} style={{ flex: 1 }} />
          <Button label="再来一节" onPress={() => { setSummary(null); setIdx(0); setLesson(null); api.startLesson("lesson").then(setLesson); }} style={{ flex: 1.3 }} />
        </View>
      </ScrollView>
    );
  }

  if (!lesson || !item) {
    return (
      <View style={styles.center}>
        <Text style={{ fontSize: 40 }}>🌱</Text>
        <Text style={styles.sub}>正在为你组课…</Text>
      </View>
    );
  }

  return (
    <ScrollView style={{ backgroundColor: c.cream }} contentContainerStyle={styles.wrap}>
      <View style={styles.head}>
        <Text onPress={onExit} style={styles.back}>
          ←
        </Text>
        <View style={{ flex: 1, marginHorizontal: 10 }}>
          <ProgressBar value={(idx + 1) / lesson.items.length} />
        </View>
        <Pill text={`${idx + 1}/${lesson.items.length}`} />
      </View>

      <Card style={{ marginTop: 6, alignItems: "center", paddingVertical: 26 }}>
        <Text style={{ fontSize: 58 }}>{item.emoji}</Text>
        {item.type === "phonics" ? <Text style={styles.blend}>{item.text.split("→")[0]}</Text> : null}
        <Text style={styles.word}>{item.answer}</Text>
        <Text style={styles.tiny}>
          {mode === "speak" ? "听一听，然后大声跟读" : mode === "type" ? "听一听，把它拼出来" : "听一听，选出你听到的"}
        </Text>
        <Button label="🔊 再听一遍" variant="soft" onPress={() => speak(item.answer, lesson.level.accent)} style={{ marginTop: 14, alignSelf: "stretch" }} />
      </Card>

      {!feedback ? (
        <View style={{ marginTop: 16, gap: 10 }}>
          {mode === "choice" ? (
            (item.options || [])
              .slice()
              .sort(() => Math.random() - 0.5)
              .map((opt) => {
                const label = opt.includes("→") ? opt.split("→").pop()!.trim() : opt;
                return <Button key={opt} label={label} variant="ghost" onPress={() => submit(opt, "choice")} />;
              })
          ) : (
            <>
              {mode === "speak" ? (
                <Card style={{ backgroundColor: c.skySoft, borderColor: "#D3E7F6" }}>
                  <Text style={{ color: "#2B5F80", fontSize: 12.5, lineHeight: 19 }}>
                    参考客户端默认用键盘模拟语音输入；正式版接入原生录音 + 云端音素评测（见 docs/05 技术架构）。
                  </Text>
                </Card>
              ) : null}
              <TextInput
                style={styles.input}
                value={typed}
                onChangeText={setTyped}
                placeholder={mode === "speak" ? "把你读的内容打出来…" : "Type the sentence…"}
                placeholderTextColor={c.muted}
                autoCapitalize="none"
              />
              <Button label={mode === "speak" ? "检查发音" : "提交"} onPress={() => typed.trim() && submit(typed.trim(), mode)} />
            </>
          )}
        </View>
      ) : (
        <View style={{ marginTop: 16 }}>
          <Card style={{ backgroundColor: feedback.correct ? c.leafSoft : c.sunSoft, borderColor: feedback.correct ? "#CDE8D6" : "#F3E0B4" }}>
            <Text style={{ fontSize: 16, fontWeight: "800", color: c.ink }}>
              {feedback.correct ? "对了！" : "接近了，我们一起看"}  <Text style={styles.tiny}>+{feedback.xp} XP</Text>
            </Text>
            {!feedback.correct ? (
              <Text style={{ marginTop: 6, color: c.ink2 }}>
                正确说法：<Text style={{ fontWeight: "800", color: c.leafDark }}>{feedback.expected}</Text> · {feedback.zh}
              </Text>
            ) : null}
            {feedback.score !== undefined ? <Text style={styles.tiny}>发音 {feedback.score} 分</Text> : null}
            {feedback.tips?.[0] ? <Text style={styles.tiny}>{feedback.tips[0]}</Text> : null}
            <Text style={[styles.tiny, { marginTop: 8 }]}>{feedback.growth_tip}</Text>
            {feedback.new_badges?.length ? (
              <Text style={[styles.tiny, { marginTop: 8, color: c.leafDark }]}>
                🏅 {feedback.new_badges.map((b) => `${b.emoji} ${b.name_zh}`).join("、")}
              </Text>
            ) : null}
          </Card>
          <View style={{ flexDirection: "row", gap: 10, marginTop: 12 }}>
            <Button label="🔊 再听一遍" variant="ghost" onPress={() => speak(item.answer, lesson.level.accent)} style={{ flex: 1 }} />
            <Button label={idx + 1 >= lesson.items.length ? "完成本节" : "下一个"} onPress={next} style={{ flex: 1.4 }} />
          </View>
        </View>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  wrap: { padding: 18, paddingBottom: 40 },
  center: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: c.cream, padding: 24 },
  head: { flexDirection: "row", alignItems: "center", marginBottom: 8 },
  back: { fontSize: 22, color: c.ink2, paddingHorizontal: 6 },
  blend: { fontSize: 14, letterSpacing: 3, color: c.muted, marginTop: 8 },
  word: { fontSize: 32, fontWeight: "800", color: c.ink, marginTop: 4, textAlign: "center" },
  tiny: { fontSize: 11.5, color: c.muted, marginTop: 6, lineHeight: 17 },
  input: { borderWidth: 1.5, borderColor: c.line, borderRadius: 16, paddingHorizontal: 14, paddingVertical: 14, fontSize: 17, backgroundColor: c.white, color: c.ink },
  bigTitle: { fontSize: 24, fontWeight: "800", color: c.ink, marginTop: 8 },
  sub: { color: c.muted, fontSize: 13, marginTop: 6, textAlign: "center", lineHeight: 20 },
  cardTitle: { fontSize: 15, fontWeight: "800", color: c.ink, marginBottom: 8 },
});
