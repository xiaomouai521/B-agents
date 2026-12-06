/** 与 H5 共享的语义令牌。改这里，三端（H5 / iOS / Android）同步换肤。 */
export const theme = {
  color: {
    cream: "#FFF9F0",
    cream2: "#FDF1DE",
    card: "#FFFFFF",
    ink: "#22302A",
    ink2: "#42564C",
    muted: "#7D8F85",
    line: "#ECE4D6",
    leaf: "#3E9B5F",
    leafDark: "#2C7A48",
    leafSoft: "#E4F4E9",
    sun: "#F5B93E",
    sunSoft: "#FDF0D0",
    coral: "#EF7A5C",
    sky: "#5AA9E6",
    skySoft: "#E6F2FC",
    white: "#FFFFFF",
  },
  radius: { sm: 12, md: 18, lg: 24, xl: 30 },
  space: (n: number) => n * 4,
  shadow: {
    card: {
      shadowColor: "#30463A",
      shadowOpacity: 0.08,
      shadowRadius: 12,
      shadowOffset: { width: 0, height: 6 },
      elevation: 3,
    },
  },
  font: {
    en: undefined as string | undefined, // 使用系统字体，避免额外字体包拖慢首屏
  },
};
