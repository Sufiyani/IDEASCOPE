import { createTheme } from "@mui/material/styles";

const theme = createTheme({
  palette: {
    mode: "light",
    primary: { main: "#1F3A5F", contrastText: "#FFFFFF" },   // dark blue: buttons, sidebar
    secondary: { main: "#1F6FB2", contrastText: "#FFFFFF" }, // sky blue: links, highlights
    background: { default: "#F5F7FA", paper: "#FFFFFF" },
    text: { primary: "#1A2433", secondary: "#5A6B7F" },
    divider: "#DDE3EA",
    success: { main: "#2E7D32" }, // safe, accepted
    warning: { main: "#ED6C02" }, // warning, quota nearly full
    error: { main: "#C62828" },   // high risk, full, disapproved
    info: { main: "#0277BD" },
  },
  shape: { borderRadius: 8 },
  typography: {
    fontFamily: '"Inter", "Roboto", "Helvetica", "Arial", sans-serif',
    button: { textTransform: "none", fontWeight: 600 },
  },
  components: {
    MuiPaper: { styleOverrides: { root: { boxShadow: "0 1px 3px rgba(16,24,40,0.08)" } } },
  },
});

export default theme;
