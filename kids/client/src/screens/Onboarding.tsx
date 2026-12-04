import React, { useState } from "react";
import { Alert, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { api, saveSession } from "../api";
import { Button, Card } from "../components";
import { theme } from "../theme";

const c = theme.color;
const AGES = [3, 4, 5, 6, 7, 8, 9, 10, 11, 12];

export default function Onboarding({ onDone }: { onDone: () => void }) {
  const [mode, setMode] = useState<"new" | "login">("new");
  const [name, setName] = useState("");
  const [age, setAge] = useState(6);
  const [pin, setPin] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);

  const goalFor = (a: number) => (a <= 5 ? 8 : a <= 8 ? 12 : 18);

  async function create() {
    if (!name.trim()) return Alert.alert("先给孩子起个小名吧");
    if (pin.length < 4) return Alert.alert("PIN 至少 4 位");
    setBusy(true);
    try {
      const fam = await api.createFamily(pin);
      const created = await api.createChild(fam.token, { name: name.trim(), age, daily_goal: goalFor(age) });
      const picked = await api.selectChild(fam.token, created.child.id);
      await saveSession({ token: picked.token, parentToken: fam.token, role: "child", child: picked.child, familyCode: fam.family_code });
      onDone();
    } catch (e: any) {
      Alert.alert("没成功", e.message);
    } finally {
      setBusy(false);
    }
  }

  async function login() {
    setBusy(true);
    try {
      const fam = await api.login(code.trim().toUpperCase(), pin.trim());
      if (!fam.children.length) {
        await saveSession({ token: "", parentToken: fam.token, role: "parent", familyCode: fam.code });
        return onDone();
      }
      const picked = await api.selectChild(fam.token, fam.children[0].id);
      await saveSession({ token: picked.token, parentToken: fam.token, role: "child", child: picked.child, familyCode: fam.code });
      onDone();
    } catch (e: any) {
      Alert.alert("登录失败", e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <ScrollView style={{ backgroundColor: c.cream }} contentContainerStyle={styles.wrap}>
      <Text style={styles.brand}>STARSPROUT · 星芽英语</Text>
      <Text style={styles.title}>每天 1 分钟，{"\n"}让英语长成一棵树。</Text>
      <Text style={styles.sub}>
        为 3-12 岁设计：AI 导师陪说、间隔复习记牢、成长花园看得见。{"\n"}不排名、不催命，只和昨天的自己比。
      </Text>

      {mode === "new" ? (
        <Card>
          <Text style={styles.label}>孩子的小名</Text>
          <TextInput style={styles.input} value={name} onChangeText={setName} placeholder="例如 Lily / 豆豆" placeholderTextColor={c.muted} maxLength={12} />

          <Text style={[styles.label, { marginTop: 14 }]}>年龄</Text>
          <View style={styles.ageWrap}>
            {AGES.map((a) => (
              <Text
                key={a}
                onPress={() => setAge(a)}
                style={[styles.age, age === a && styles.ageOn]}
              >
                {a}
              </Text>
            ))}
          </View>

          <Text style={[styles.label, { marginTop: 14 }]}>家长 PIN（4 位）</Text>
          <TextInput
            style={styles.input}
            value={pin}
            onChangeText={setPin}
            keyboardType="number-pad"
            secureTextEntry
            maxLength={6}
            placeholder="用于家长区与找回"
            placeholderTextColor={c.muted}
          />

          <Button label={busy ? "正在创建…" : "开始第一节课"} onPress={create} disabled={busy} style={{ marginTop: 18 }} />
          <Text style={styles.privacy}>我们只保存小名和年龄，不收集真实姓名、学校或照片。</Text>
        </Card>
      ) : (
        <Card>
          <Text style={styles.label}>家庭码</Text>
          <TextInput style={styles.input} value={code} onChangeText={setCode} autoCapitalize="characters" placeholder="6 位家庭码" placeholderTextColor={c.muted} />
          <Text style={[styles.label, { marginTop: 14 }]}>家长 PIN</Text>
          <TextInput style={styles.input} value={pin} onChangeText={setPin} keyboardType="number-pad" secureTextEntry maxLength={6} />
          <Button label={busy ? "正在进入…" : "进入"} onPress={login} disabled={busy} style={{ marginTop: 18 }} />
        </Card>
      )}

      <Text style={{ textAlign: "center", color: c.muted, fontSize: 12, marginTop: 18 }}>
        {mode === "new" ? "已有家庭码？" : "第一次使用？"}
      </Text>
      <Button label={mode === "new" ? "用家庭码登录" : "创建一个家庭"} variant="ghost" onPress={() => setMode(mode === "new" ? "login" : "new")} style={{ marginTop: 8 }} />
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  wrap: { padding: 24, paddingTop: 64, paddingBottom: 60 },
  brand: { color: c.leafDark, fontWeight: "800", letterSpacing: 3, fontSize: 12 },
  title: { fontSize: 32, fontWeight: "800", color: c.ink, marginTop: 12, lineHeight: 40 },
  sub: { color: c.muted, fontSize: 14, lineHeight: 23, marginTop: 10, marginBottom: 22 },
  label: { fontSize: 12.5, fontWeight: "800", color: c.ink2, marginBottom: 7 },
  input: {
    borderWidth: 1.5,
    borderColor: c.line,
    borderRadius: 16,
    paddingHorizontal: 14,
    paddingVertical: 13,
    fontSize: 16,
    color: c.ink,
    backgroundColor: c.white,
  },
  ageWrap: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  age: {
    width: 48,
    textAlign: "center",
    paddingVertical: 11,
    borderRadius: 13,
    borderWidth: 1.5,
    borderColor: c.line,
    color: c.ink2,
    fontWeight: "700",
    overflow: "hidden",
    backgroundColor: c.white,
  },
  ageOn: { borderColor: c.leaf, backgroundColor: c.leafSoft, color: c.leafDark },
  privacy: { fontSize: 11, color: c.muted, marginTop: 12, lineHeight: 18 },
});
