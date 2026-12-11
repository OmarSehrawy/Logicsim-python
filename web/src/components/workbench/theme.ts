export interface CanvasTheme {
  bg: string;
  gridMinor: string;
  gridMajor: string;
  ink: string;
  muted: string;
  selectBox: string;
  gateFill: string;
  icFill: string;
  icHeaderFill: string;
  switchOn: string;
  switchOff: string;
  switchTextOn: string;
  switchTextOff: string;
  lampOn: string;
  lampGlow: string;
  lampOff: string;
  wireOn: string;
  wireOff: string;
  wireSel: string;
  wireDraft: string;
  dotOff: string;
  segBox: string;
  segScreen: string;
  segOn: string;
  segOff: string;
  segLabelOn: string;
  segLabelOff: string;
  commentBg: string;
  commentBorder: string;
  commentText: string;
  ghostTint: string;
}

export const CANVAS_THEMES: Record<"light" | "dark", CanvasTheme> = {
  light: {
    bg: "#fafbfd",
    gridMinor: "#e6ebf2",
    gridMajor: "#d4dce8",
    ink: "#151b26",
    muted: "#5b677c",
    selectBox: "#1b64d8",
    gateFill: "#ffffff",
    icFill: "#f4f8ff",
    icHeaderFill: "#e4edfc",
    switchOn: "#c2f0d0",
    switchOff: "#eceff4",
    switchTextOn: "#0d572a",
    switchTextOff: "#1f2937",
    lampOn: "#fbd038",
    lampGlow: "rgba(245, 196, 34, 0.35)",
    lampOff: "#e9edf3",
    wireOn: "#128a42",
    wireOff: "#788496",
    wireSel: "#d63333",
    wireDraft: "#1b64d8",
    dotOff: "#ffffff",
    segBox: "#eef1f6",
    segScreen: "#181c24",
    segOn: "#ff3b30",
    segOff: "#2e3440",
    segLabelOn: "#ffffff",
    segLabelOff: "#7c8596",
    commentBg: "#fffbe6",
    commentBorder: "#c9a409",
    commentText: "#23262e",
    ghostTint: "rgba(27, 100, 216, 0.14)",
  },
  dark: {
    bg: "#12151b",
    gridMinor: "#1c212c",
    gridMajor: "#262d3c",
    ink: "#d7dfec",
    muted: "#8c98ad",
    selectBox: "#589dff",
    gateFill: "#1e232d",
    icFill: "#1a2230",
    icHeaderFill: "#222e42",
    switchOn: "#1b6436",
    switchOff: "#252b36",
    switchTextOn: "#f0fdf4",
    switchTextOff: "#dce3EE",
    lampOn: "#f5c518",
    lampGlow: "rgba(245, 197, 24, 0.3)",
    lampOff: "#252b36",
    wireOn: "#34d068",
    wireOff: "#6c7688",
    wireSel: "#ff6b6b",
    wireDraft: "#589dff",
    dotOff: "#181c24",
    segBox: "#1e232d",
    segScreen: "#0c0e13",
    segOn: "#ff473e",
    segOff: "#242a35",
    segLabelOn: "#ffffff",
    segLabelOff: "#657082",
    commentBg: "#2a2719",
    commentBorder: "#a18619",
    commentText: "#f1ebd7",
    ghostTint: "rgba(88, 157, 255, 0.18)",
  },
};
