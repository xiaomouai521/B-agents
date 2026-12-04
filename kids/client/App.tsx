import React, { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, SafeAreaView, StyleSheet, Text, View } from "react-native";
import { StatusBar } from "expo-status-bar";
import { api, loadSession, Me, saveSession, Session } from "./src/api";
import { theme } from "./src/theme";
import Onboarding from "./src/screens/Onboarding";
import Today from "./src/screens/Today";
import Lesson from "./src/screens/Lesson";
import Garden from "./src/screens/Garden";
import Chat from "./src/screens/Chat";
import Parent from "./src/screens/Parent";

const c = theme.color;
type Tab = "today" | "garden" | "chat" | "parent";

const TABS: { id: Tab; icon: string; label: string }[] = [
  { id: "today", icon: "☀️", label: "今日" },
  { id: "garden", icon: "🌳", label: "花园" },
  { id: "chat", icon: "💬", label: "导师" },
  { id: "parent", icon: "🏠", label: "家长" },
];

export default function App() {
  const [booting, setBooting] = useState(true);
  const [session, setSession] = useState<Session | null>(null);
  const [me, setMe] = useState<Me | null>(null);
  const [tab, setTab] = useState<Tab>("today");
  const [inLesson, setInLesson] = useState<null | "lesson" | "review">(null);

  const refresh = useCallback(async () => {
    try {
      const data = await api.me();
      setMe(data);
    } catch {
      setMe(null);
    }
  }, []);

  useEffect(() => {
    (async () => {
      const s = await loadSession();
      setSession(s);
      if (s?.token) await refresh();
      setBooting(false);
    })();
  }, [refresh]);

  if (booting) {
    return (
      <View style={styles.center}>
        <StatusBar style="dark" />
        <Text style={{ fontSize: 44 }}>🌱</Text>
        <ActivityIndicator color={c.leaf} style={{ marginTop: 12 }} />
      </View>
    );
  }

  if (!session || (!session.token && session.role !== "parent")) {
    return (
      <SafeAreaView style={{ flex: 1, backgroundColor: c.cream }}>
        <StatusBar style="dark" />
        <Onboarding
          onDone={async () => {
            const s = await loadSession();
            setSession(s);
            await refresh();
            setTab("today");
          }}
        />
      </SafeAreaView>
    );
  }

  if (!me) {
    return (
      <View style={styles.center}>
        <Text style={{ fontSize: 40 }}>🌱</Text>
        <Text style={{ color: c.muted, marginTop: 10 }}>正在唤醒小芽…</Text>
      </View>
    );
  }

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: c.cream }}>
      <StatusBar style="dark" />
      {inLesson ? (
        <Lesson me={me} kind={inLesson} onExit={() => setInLesson(null)} onFinish={async () => { setInLesson(null); setTab("today"); await refresh(); }} />
      ) : (
        <>
          <View style={{ flex: 1 }}>
            {tab === "today" && <Today me={me} onStart={() => setInLesson("lesson")} onGarden={() => setTab("garden")} />}
            {tab === "garden" && <Garden me={me} onChanged={refresh} />}
            {tab === "chat" && <Chat me={me} />}
            {tab === "parent" && <Parent me={me} onBack={() => setTab("today")} />}
          </View>
          <View style={styles.tabbar}>
            {TABS.map((t) => (
              <Pressable key={t.id} onPress={() => setTab(t.id)} style={[styles.tab, tab === t.id && styles.tabOn]}>
                <Text style={{ fontSize: 20 }}>{t.icon}</Text>
                <Text style={[styles.tabLabel, tab === t.id && { color: c.leafDark }]}>{t.label}</Text>
              </Pressable>
            ))}
          </View>
        </>
      )}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  center: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: c.cream },
  tabbar: { flexDirection: "row", borderTopWidth: 1, borderTopColor: c.line, backgroundColor: "rgba(255,252,246,0.96)", paddingBottom: 8, paddingTop: 6 },
  tab: { flex: 1, alignItems: "center", paddingVertical: 6, marginHorizontal: 4, borderRadius: 14 },
  tabOn: { backgroundColor: c.leafSoft },
  tabLabel: { fontSize: 10.5, color: c.muted, fontWeight: "700", marginTop: 2 },
});
