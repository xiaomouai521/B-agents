import React, { useState } from "react";
import { Modal, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { api, Me } from "../api";
import { Button, Card, Pill, ProgressBar, SectionTitle } from "../components";
import { theme } from "../theme";

const c = theme.color;
const GLYPH: Record<string, string> = { seed: "🌰", sprout: "🌱", leaves: "🌿", bud: "🌷", bloom: "🌻", tree: "🌳", forest: "🌲" };
const SKILL_ZH: Record<string, string> = { listening: "听力", speaking: "口语", vocabulary: "词汇", phonics: "拼读", reading: "阅读", grammar: "语法" };

export default function Garden({ me, onChanged }: { me: Me; onChanged: () => void }) {
  const [showPlan, setShowPlan] = useState(false);
  const [cue, setCue] = useState(me.habit.intention?.cue || "晚饭后");
  const [time, setTime] = useState(me.habit.intention?.time || "19:30");

  async function savePlan() {
    await api.intention(cue, time);
    setShowPlan(false);
    onChanged();
  }

  const g = me.progress.garden;
  const glyph = GLYPH[g.stage] || "🌱";

  return (
    <ScrollView style={{ backgroundColor: c.cream }} contentContainerStyle={styles.wrap}>
      <View style={{ alignItems: "center", marginBottom: 14 }}>
        <Text style={{ fontSize: 13, color: c.muted }}>成长花园</Text>
        <Text style={{ fontSize: 22, fontWeight: "800", color: c.ink, marginTop: 2 }}>不看排名，只看自己</Text>
      </View>

      <View style={styles.gardenHero}>
        <View style={styles.scene}>
          {Array.from({ length: 10 }).map((_, i) => (
            <Text key={i} style={{ fontSize: 26, opacity: i < Math.max(1, Math.round(g.progress * 10)) ? 1 : 0.2 }}>
              {i % 3 === 0 ? glyph : i % 3 === 1 ? "🌿" : "🌱"}
            </Text>
          ))}
        </View>
        <Text style={{ fontSize: 16, fontWeight: "800", color: c.ink }}>{g.label}</Text>
        <Text style={styles.tiny}>
          {g.points} 成长值{g.next_at ? ` · 还差 ${g.next_at - g.points}` : " · 已长成小小森林"}
        </Text>
        <View style={{ marginTop: 10 }}>
          <ProgressBar value={g.progress} />
        </View>
      </View>

      <Card style={{ marginTop: 14 }}>
        <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
          <Text style={{ fontWeight: "800", color: c.ink }}>等级 · {me.progress.level.name_zh}</Text>
          <Pill text={`⚡ ${me.progress.xp} XP`} tone="sun" />
        </View>
        <ProgressBar value={me.progress.level.progress} />
        <Text style={styles.tiny}>
          {me.progress.level.next_at ? `再获得 ${me.progress.level.next_at - me.progress.xp} XP 升到「${me.progress.level.next_name}」` : "已达到最高阶段"}
        </Text>
      </Card>

      <Card style={{ marginTop: 14 }}>
        <SectionTitle title="能力分布" hint={`CEFR ${me.child.level.cefr}`} />
        {Object.entries(me.progress.mastery.skills).map(([k, v]) => (
          <View key={k} style={styles.skillRow}>
            <Text style={{ fontSize: 12, color: c.ink2, width: 44 }}>{SKILL_ZH[k] || k}</Text>
            <View style={{ flex: 1 }}>
              <ProgressBar value={v.percent} color={c.sky} />
            </View>
            <Text style={{ fontSize: 11, color: c.muted, width: 44, textAlign: "right" }}>{v.mastered}/{v.total}</Text>
          </View>
        ))}
        <Text style={styles.tiny}>「掌握」= 能在间隔复习里稳定回忆，不是一次答对。</Text>
      </Card>

      <Card style={{ marginTop: 14 }}>
        <SectionTitle title="徽章墙" hint={`${me.badges.filter((b) => b.earned).length}/${me.badges.length}`} />
        <View style={styles.badges}>
          {me.badges.map((b) => (
            <View key={b.id} style={[styles.badge, b.earned && styles.badgeOn]}>
              <Text style={{ fontSize: 22, opacity: b.earned ? 1 : 0.3 }}>{b.emoji}</Text>
              <Text style={[styles.tiny, { textAlign: "center", color: b.earned ? c.ink2 : c.muted }]}>{b.name_zh}</Text>
            </View>
          ))}
        </View>
      </Card>

      <Card style={{ marginTop: 14 }}>
        <SectionTitle title="我的习惯计划" hint="如果…那么…" />
        {me.habit.intention ? (
          <Text style={{ fontSize: 14, lineHeight: 22, color: c.ink }}>
            每天 <Text style={{ fontWeight: "800" }}>{me.habit.intention.time}</Text>，{me.habit.intention.cue}，我就打开星芽学 1 分钟。
          </Text>
        ) : (
          <Text style={styles.tiny}>给自己一个具体的「触发点」，比「我要坚持」有用 3 倍。</Text>
        )}
        <Button label={me.habit.intention ? "调整计划" : "设一个 1 分钟计划"} variant="ghost" onPress={() => setShowPlan(true)} style={{ marginTop: 12 }} />
      </Card>

      <Modal visible={showPlan} transparent animationType="slide" onRequestClose={() => setShowPlan(false)}>
        <View style={styles.modalMask}>
          <View style={styles.modal}>
            <Text style={{ fontSize: 20, fontWeight: "800", color: c.ink }}>我的 1 分钟计划</Text>
            <Text style={[styles.tiny, { marginTop: 6 }]}>习惯靠固定触发点，不靠意志力。</Text>

            <Text style={styles.label}>在什么之后</Text>
            <TextInput style={styles.input} value={cue} onChangeText={setCue} placeholder="例如：晚饭后" placeholderTextColor={c.muted} />
            <Text style={styles.label}>几点</Text>
            <TextInput style={styles.input} value={time} onChangeText={setTime} placeholder="19:30" placeholderTextColor={c.muted} />

            <View style={{ flexDirection: "row", gap: 10, marginTop: 18 }}>
              <Button label="先不设" variant="ghost" onPress={() => setShowPlan(false)} style={{ flex: 1 }} />
              <Button label="保存计划" onPress={savePlan} style={{ flex: 1.4 }} />
            </View>
            <Text style={styles.tiny}>每周自动补签 1 次：断了不清零，也不扣经验。</Text>
          </View>
        </View>
      </Modal>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  wrap: { padding: 20, paddingBottom: 40 },
  gardenHero: { backgroundColor: "#EAF7EE", borderRadius: 24, padding: 18, borderWidth: 1, borderColor: "#DCEEE2", alignItems: "center" },
  scene: { flexDirection: "row", flexWrap: "wrap", justifyContent: "center", gap: 2, marginBottom: 8 },
  tiny: { fontSize: 11.5, color: c.muted, marginTop: 6, lineHeight: 17 },
  skillRow: { flexDirection: "row", alignItems: "center", gap: 10, marginBottom: 10 },
  badges: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  badge: { width: "23%", alignItems: "center", paddingVertical: 10, borderRadius: 14, borderWidth: 1, borderColor: c.line, backgroundColor: c.white },
  badgeOn: { backgroundColor: "#FFFDF6", borderColor: "#F0E2BD" },
  modalMask: { flex: 1, backgroundColor: "rgba(30,40,34,0.34)", justifyContent: "flex-end" },
  modal: { backgroundColor: c.white, borderTopLeftRadius: 26, borderTopRightRadius: 26, padding: 22, paddingBottom: 34 },
  label: { fontSize: 12.5, fontWeight: "800", color: c.ink2, marginTop: 14, marginBottom: 6 },
  input: { borderWidth: 1.5, borderColor: c.line, borderRadius: 16, paddingHorizontal: 14, paddingVertical: 12, fontSize: 16, color: c.ink },
});
