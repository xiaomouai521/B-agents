import React from "react";
import { Pressable, StyleSheet, Text, View, ViewStyle } from "react-native";
import { theme } from "./theme";

const c = theme.color;

export function Card({ children, style }: { children: React.ReactNode; style?: ViewStyle }) {
  return <View style={[styles.card, style]}>{children}</View>;
}

export function Button({
  label,
  onPress,
  variant = "solid",
  disabled,
  style,
}: {
  label: string;
  onPress: () => void;
  variant?: "solid" | "ghost" | "soft" | "sun";
  disabled?: boolean;
  style?: ViewStyle;
}) {
  const bg = variant === "solid" ? c.leaf : variant === "sun" ? c.sun : variant === "soft" ? c.leafSoft : c.white;
  const fg = variant === "solid" ? c.white : variant === "sun" ? "#4A3200" : c.leafDark;
  return (
    <Pressable
      onPress={onPress}
      disabled={disabled}
      style={({ pressed }) => [
        styles.btn,
        { backgroundColor: bg, opacity: disabled ? 0.5 : pressed ? 0.92 : 1 },
        variant === "ghost" && { borderWidth: 1.5, borderColor: "#CFE6D7" },
        style,
      ]}
    >
      <Text style={[styles.btnLabel, { color: fg }]}>{label}</Text>
    </Pressable>
  );
}

export function Pill({ text, tone = "cream" }: { text: string; tone?: "cream" | "leaf" | "sun" | "sky" }) {
  const bg = tone === "leaf" ? c.leafSoft : tone === "sun" ? c.sunSoft : tone === "sky" ? c.skySoft : c.cream2;
  const fg = tone === "leaf" ? c.leafDark : tone === "sun" ? "#8A5F06" : tone === "sky" ? "#2B6F9E" : c.ink2;
  return (
    <View style={[styles.pill, { backgroundColor: bg }]}>
      <Text style={{ color: fg, fontSize: 12, fontWeight: "700" }}>{text}</Text>
    </View>
  );
}

export function ProgressBar({ value, color = c.leaf }: { value: number; color?: string }) {
  return (
    <View style={styles.bar}>
      <View style={[styles.barFill, { width: `${Math.max(0, Math.min(1, value)) * 100}%`, backgroundColor: color }]} />
    </View>
  );
}

export function SectionTitle({ title, hint }: { title: string; hint?: string }) {
  return (
    <View style={{ flexDirection: "row", alignItems: "baseline", gap: 8, marginBottom: 10 }}>
      <Text style={{ fontSize: 15, fontWeight: "800", color: c.ink }}>{title}</Text>
      {hint ? <Text style={{ fontSize: 11, color: c.muted }}>{hint}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: c.card,
    borderRadius: theme.radius.lg,
    padding: 18,
    borderWidth: 1,
    borderColor: c.line,
    ...theme.shadow.card,
  },
  btn: {
    paddingVertical: 15,
    paddingHorizontal: 18,
    borderRadius: theme.radius.md,
    alignItems: "center",
    justifyContent: "center",
  },
  btnLabel: { fontSize: 16, fontWeight: "800" },
  pill: { paddingHorizontal: 11, paddingVertical: 6, borderRadius: 999, alignSelf: "flex-start" },
  bar: { height: 9, borderRadius: 99, backgroundColor: "#E8EFE8", overflow: "hidden" },
  barFill: { height: "100%", borderRadius: 99 },
});
