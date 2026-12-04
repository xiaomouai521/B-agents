import React, { useEffect, useState } from "react";
import { ScrollView, StyleSheet, Text, View } from "react-native";
import { api, Me } from "../api";
import { speak } from "../speech";
import { Button, Card, Pill, ProgressBar, SectionTitle } from "../components";
import { theme } from "../theme";

const c = theme.color;

export default function Today({ me, onStart, onGarden }: { me: Me; onStart: () => void; onGarden: () => void }) {
  const [card, setCard] = useState<{ text: string; zh: string; emoji: string; parent_prompt: string } | null>(null);

  useEffect(() => {
    api.dailyCard().then(setCard).catch(() => {});
  }, []);

  const habit = me.habit;
  const goal = Math.min(1, habit.today_minutes / Math.max(1, habit.goal_minutes));

  return (
    <ScrollView style={{ backgroundColor: c.cream }} contentContainerStyle={styles.wrap}>
      <View style={styles.topbar}>
        <View>
          <Text style={styles.hello}>今天也一起长大</Text>
          <Text style={styles.name}>{me.child.name}</Text>
        </View>
        <View style={styles.avatar}>
          <Text style={{ fontSize: 24 }}>🌱</Text>
        </View>
      </View>

      <View style={styles.hero}>
        <View style={styles.streakChip}>
          <Text style={styles.streakText}>🔥 连续 {habit.streak} 天 · 最长 {habit.best} 天</Text>
        </View>
        <Text style={styles.heroTitle}>{habit.goal_done ? "今天的小目标，完成啦" : "今天只需要 1 分钟"}</Text>
        <Text style={styles.heroSub}>{habit.message}</Text>
        <View style={{ flexDirection: "row", gap: 10, marginTop: 18 }}>
          <Button label="开始今天的课 →" onPress={onStart} style={{ flex: 1 }} />
          {me.review_due > 0 ? <Button label={`复习 ${me.review_due}`} variant="ghost" onPress={onStart} /> : null}
        </View>
      </View>

      <Card style={{ marginTop: 14 }}>
        <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
          <Text style={{ fontWeight: "800", fontSize: 15 }}>今日目标</Text>
          <Pill text={habit.goal_done ? "已达标" : "进行中"} tone={habit.goal_done ? "leaf" : "sun"} />
        </View>
        <ProgressBar value={goal} />
        <Text style={styles.tiny}>
          {habit.today_minutes} / {habit.goal_minutes} 分钟 · 答对 {me.today.correct}/{me.today.answered} · 开口 {me.today.speaking} 次
        </Text>
        <Text style={[styles.tiny, { marginTop: 4 }]}>地板值 {habit.goal_minutes} 分钟：做完一节就算达标，多学是礼物不是任务。</Text>
      </Card>

      <Card style={{ marginTop: 14 }}>
        <SectionTitle title="今天的小任务" hint="完成 2 个就很好" />
        {me.quests.daily.map((q) => (
          <View key={q.id} style={styles.quest}>
            <Text style={{ fontSize: 22, width: 34 }}>{q.emoji}</Text>
            <View style={{ flex: 1 }}>
              <Text style={{ fontSize: 14, fontWeight: "600", color: c.ink }}>{q.title}</Text>
              <Text style={styles.tiny}>{q.progress}/{q.target} · {q.title_en}</Text>
              <View style={{ marginTop: 6 }}>
                <ProgressBar value={q.progress / q.target} />
              </View>
            </View>
            <Text style={{ color: q.done ? c.leaf : c.muted, fontWeight: "800" }}>{q.done ? "✓" : "→"}</Text>
          </View>
        ))}
      </Card>

      {card ? (
        <Card style={{ marginTop: 14 }}>
          <SectionTitle title="给家长的一句话" hint="10 秒就能用" />
          <View style={{ flexDirection: "row", gap: 12 }}>
            <Text style={{ fontSize: 30 }}>{card.emoji}</Text>
            <View style={{ flex: 1 }}>
              <Text style={{ fontSize: 19, fontWeight: "800", color: c.ink }}>{card.text}</Text>
              <Text style={styles.tiny}>{card.zh}</Text>
            </View>
          </View>
          <Button label="🔊 听一遍" variant="soft" onPress={() => speak(card.text, me.child.level.accent)} style={{ marginTop: 12 }} />
          <Text style={[styles.tiny, { marginTop: 10 }]}>{card.parent_prompt}</Text>
        </Card>
      ) : null}

      <Card style={{ marginTop: 14 }}>
        <View style={{ flexDirection: "row", alignItems: "center", gap: 14 }}>
          <Text style={{ fontSize: 34 }}>{me.progress.garden.emoji}</Text>
          <View style={{ flex: 1 }}>
            <Text style={{ fontWeight: "800", color: c.ink }}>{me.progress.garden.label} · {me.progress.garden.points} 点成长值</Text>
            <View style={{ marginTop: 8 }}>
              <ProgressBar value={me.progress.garden.progress} />
            </View>
            <Text style={[styles.tiny, { marginTop: 6 }]}>花园不会枯萎，断一天也不会失去什么。</Text>
          </View>
        </View>
        <Button label="看看我的花园" variant="ghost" onPress={onGarden} style={{ marginTop: 12 }} />
      </Card>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  wrap: { padding: 20, paddingBottom: 40 },
  topbar: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: 16 },
  hello: { color: c.muted, fontSize: 13 },
  name: { fontSize: 24, fontWeight: "800", color: c.ink, marginTop: 2 },
  avatar: { width: 46, height: 46, borderRadius: 15, backgroundColor: c.leafSoft, alignItems: "center", justifyContent: "center" },
  hero: { backgroundColor: c.leaf, borderRadius: 28, padding: 22 },
  streakChip: { alignSelf: "flex-start", backgroundColor: "rgba(255,255,255,0.18)", borderRadius: 999, paddingHorizontal: 12, paddingVertical: 7 },
  streakText: { color: c.white, fontSize: 12.5, fontWeight: "700" },
  heroTitle: { color: c.white, fontSize: 25, fontWeight: "800", marginTop: 14, lineHeight: 32 },
  heroSub: { color: "rgba(255,255,255,0.9)", fontSize: 13, marginTop: 6, lineHeight: 20 },
  tiny: { fontSize: 11.5, color: c.muted, marginTop: 6, lineHeight: 17 },
  quest: { flexDirection: "row", alignItems: "flex-start", gap: 10, paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: "#F2ECE0" },
});
