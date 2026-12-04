import React, { useEffect, useState } from "react";
import { Alert, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { api, ApiError, BillingState, loadSession, Me, saveSession } from "../api";
import { Button, Card, Pill, ProgressBar, SectionTitle } from "../components";
import { theme } from "../theme";

const c = theme.color;

export default function Parent({ me, onBack }: { me: Me; onBack: () => void }) {
  const [pin, setPin] = useState("");
  const [code, setCode] = useState<string>("");
  const [overview, setOverview] = useState<any>(null);
  const [report, setReport] = useState<any>(null);
  const [needPin, setNeedPin] = useState(false);
  const [bill, setBill] = useState<BillingState | null>(null);

  useEffect(() => {
    loadSession().then((s) => {
      if (!s) return;
      setCode(s.familyCode || "");
      if (s.parentToken) {
        // 已有家长令牌：直接拉取
        api
          .parentOverview()
          .then((ov) => {
            setOverview(ov);
            const kid = ov.children?.[0];
            if (kid) api.parentReport(kid.child.id).then(setReport).catch(() => {});
            api.billingMe().then(setBill).catch(() => {});
          })
          .catch(() => setNeedPin(true));
      } else {
        setNeedPin(true);
      }
    });
  }, []);

  async function login() {
    try {
      const fam = await api.login(code.trim().toUpperCase(), pin.trim());
      const cur = await loadSession();
      await saveSession({ ...(cur || { role: "child" }), parentToken: fam.token, familyCode: fam.code, role: "parent" } as any);
      const ov = await api.parentOverview();
      setOverview(ov);
      const kid = ov.children?.[0];
      if (kid) api.parentReport(kid.child.id).then(setReport).catch(() => {});
      api.billingMe().then(setBill).catch(() => {});
      setNeedPin(false);
    } catch (e: any) {
      Alert.alert("验证失败", e.message);
    }
  }

  async function checkout(plan: "plus" | "family") {
    // 沙箱支付：不扣款，只验证权益与配额链路（真实环境换成支付 SDK 回调）
    try {
      const receipt = await api.checkout(plan, "year");
      setBill(receipt.entitlement);
      Alert.alert("已开通", `${receipt.plan_name} 到期时间 ${receipt.expires_at.slice(0, 10)}${receipt.sandbox ? "（沙箱环境不扣款）" : ""}`);
    } catch (e) {
      const err = e as ApiError;
      Alert.alert("开通失败", err.message);
    }
  }

  async function setGoal(minutes: number) {
    await api.setGoal(me.child.id, minutes);
    Alert.alert("已更新", "新的每日目标立即生效。");
  }

  if (needPin) {
    return (
      <ScrollView style={{ backgroundColor: c.cream }} contentContainerStyle={styles.wrap}>
        <Text style={styles.title}>家长区</Text>
        <Text style={styles.sub}>需要 PIN 验证。孩子无法进入。</Text>
        <Card>
          <Text style={styles.label}>家庭码</Text>
          <TextInput style={styles.input} value={code} onChangeText={setCode} autoCapitalize="characters" placeholder="6 位家庭码" placeholderTextColor={c.muted} />
          <Text style={[styles.label, { marginTop: 14 }]}>PIN</Text>
          <TextInput style={styles.input} value={pin} onChangeText={setPin} keyboardType="number-pad" secureTextEntry maxLength={6} />
          <Button label="进入" onPress={login} style={{ marginTop: 18 }} />
        </Card>
      </ScrollView>
    );
  }

  const kid = overview?.children?.[0];
  if (!kid) return <View style={styles.wrap}><Text style={styles.sub}>正在汇总…</Text></View>;

  return (
    <ScrollView style={{ backgroundColor: c.cream }} contentContainerStyle={styles.wrap}>
      <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
        <View>
          <Text style={{ color: c.muted, fontSize: 13 }}>家长区</Text>
          <Text style={styles.title}>{kid.child.name} · {kid.child.age} 岁</Text>
          <Text style={styles.sub}>CEFR {kid.child.level.cefr} · 连续 {kid.habit.streak} 天</Text>
        </View>
        <Pill text={`待复习 ${kid.review_due}`} tone="sun" />
      </View>

      <Card style={{ marginTop: 14 }}>
        <SectionTitle title="今天" hint={`地板值 ${kid.habit.goal_minutes} 分钟`} />
        <View style={styles.metrics}>
          {[
            [`${kid.today.minutes}`, "分钟"],
            [`${Math.round(kid.today.accuracy * 100)}%`, "正确率"],
            [`${kid.today.speaking}`, "开口"],
          ].map(([v, l]) => (
            <View key={l} style={styles.metric}>
              <Text style={styles.metricValue}>{v}</Text>
              <Text style={styles.tiny}>{l}</Text>
            </View>
          ))}
        </View>
        <Text style={styles.tiny}>{kid.habit.message}</Text>
      </Card>

      <Card style={{ marginTop: 14 }}>
        <SectionTitle title="本周" hint={`${kid.week.days} 天有学习`} />
        <View style={styles.metrics}>
          {[
            [`${kid.week.minutes}`, "分钟"],
            [`${kid.week.speaking}`, "开口次数"],
            [`${kid.week.stories}`, "故事"],
          ].map(([v, l]) => (
            <View key={l} style={styles.metric}>
              <Text style={styles.metricValue}>{v}</Text>
              <Text style={styles.tiny}>{l}</Text>
            </View>
          ))}
        </View>
        <View style={{ marginTop: 12 }}>
          <ProgressBar value={kid.mastery.percent} />
        </View>
        <Text style={styles.tiny}>已稳定掌握 {kid.mastery.mastered}/{kid.mastery.total} 个表达。</Text>
      </Card>

      {report ? (
        <Card style={{ marginTop: 14 }}>
          <SectionTitle title="本周学习报告" hint={report.week} />
          {report.highlights.map((h: string, i: number) => (
            <Text key={i} style={{ fontSize: 13, color: c.ink2, lineHeight: 21 }}>· {h}</Text>
          ))}
          <Card style={{ marginTop: 10, backgroundColor: c.sunSoft, borderColor: "#F0E2BD" }}>
            <Text style={{ fontSize: 12.5, color: "#7A5A12", lineHeight: 19 }}>{report.watch[0]}</Text>
          </Card>
          <Text style={{ fontSize: 13, color: c.ink, lineHeight: 21, marginTop: 12 }}>
            <Text style={{ fontWeight: "800" }}>本周在家可以这样玩：</Text>
            {report.home_activity}
          </Text>
        </Card>
      ) : null}

      {kid.weak_items?.length ? (
        <Card style={{ marginTop: 14 }}>
          <SectionTitle title="还不稳的表达" hint="别考他，指认就好" />
          {kid.weak_items.map((w: any) => (
            <View key={w.id} style={{ flexDirection: "row", justifyContent: "space-between", paddingVertical: 6 }}>
              <Text style={{ fontSize: 15, fontWeight: "700", color: c.ink }}>{w.text.split("→").pop().trim()}</Text>
              <Text style={styles.tiny}>{w.zh}</Text>
            </View>
          ))}
        </Card>
      ) : null}

      <Card style={{ marginTop: 14 }}>
        <SectionTitle title="每日目标" hint="短而稳定优于长而偶发" />
        <View style={{ flexDirection: "row", gap: 8 }}>
          {[5, 10, 15, 20].map((v) => (
            <Button key={v} label={`${v}`} variant={kid.habit.goal_minutes === v ? "solid" : "ghost"} onPress={() => setGoal(v)} style={{ flex: 1 }} />
          ))}
        </View>
      </Card>

      {bill ? (
        <Card style={{ marginTop: 14 }}>
          <SectionTitle title="订阅" hint={`${bill.plan_name}${bill.days_left ? ` · 还剩 ${bill.days_left} 天` : ""}`} />
          {bill.quotas.map((q) => (
            <View key={q.kind} style={{ flexDirection: "row", justifyContent: "space-between", paddingVertical: 5 }}>
              <Text style={{ fontSize: 13, color: c.ink2 }}>
                {q.label}
                {q.period === "day" ? "（今天）" : ""}
              </Text>
              <Text style={styles.tiny}>{q.used}/{q.limit}</Text>
            </View>
          ))}
          <Text style={styles.tiny}>课程、复习与读物不限次；配额只针对有服务器成本的 AI 功能。</Text>
          <View style={{ flexDirection: "row", gap: 8, marginTop: 12 }}>
            {(["plus", "family"] as const).map((plan) => (
              <Button
                key={plan}
                label={bill.plan === plan ? "当前套餐" : plan === "plus" ? "Plus ¥199/年" : "Family ¥399/年"}
                variant={bill.plan === plan ? "ghost" : "solid"}
                onPress={() => checkout(plan)}
                style={{ flex: 1 }}
              />
            ))}
          </View>
        </Card>
      ) : null}

      <Card style={{ marginTop: 14, backgroundColor: c.skySoft, borderColor: "#D3E7F6" }}>
        <Text style={{ fontSize: 12.5, color: "#2B5F80", lineHeight: 20 }}>
          隐私与安全：只保存小名、年龄与学习记录，不收集真实姓名、学校、位置或照片；AI 对话不用于训练模型。上线前需完成《儿童个人信息网络保护规定》合规评估。
        </Text>
      </Card>

      <Button label="回到孩子端" variant="ghost" onPress={onBack} style={{ marginTop: 18 }} />
      <Text style={[styles.tiny, { textAlign: "center", marginTop: 16 }]}>星芽英语 StarSprout v1.0</Text>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  wrap: { padding: 20, paddingBottom: 40 },
  title: { fontSize: 24, fontWeight: "800", color: c.ink, marginTop: 4 },
  sub: { fontSize: 12.5, color: c.muted, marginTop: 4, lineHeight: 18 },
  label: { fontSize: 12.5, fontWeight: "800", color: c.ink2, marginBottom: 7 },
  input: { borderWidth: 1.5, borderColor: c.line, borderRadius: 16, paddingHorizontal: 14, paddingVertical: 13, fontSize: 16, color: c.ink },
  metrics: { flexDirection: "row", gap: 10 },
  metric: { flex: 1, alignItems: "center", paddingVertical: 10, borderRadius: 14, borderWidth: 1, borderColor: c.line },
  metricValue: { fontSize: 21, fontWeight: "800", color: c.ink },
  tiny: { fontSize: 11.5, color: c.muted, marginTop: 6, lineHeight: 17 },
});
