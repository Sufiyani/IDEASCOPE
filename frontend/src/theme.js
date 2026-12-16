// Theme D (chosen 2026-12-16): clean light app, white surfaces, one indigo accent, Geist font.
// Colours and shapes live here so every page follows them; pages only use palette names.
import { alpha, createTheme } from '@mui/material/styles';

const INDIGO = '#4F46E5';
const INDIGO_DARK = '#3730A3';
const INDIGO_TINT = '#EEF0FF';
const BORDER = '#E6E6EF';
const FIELD_BORDER = '#DCDCE6';
const TEXT = '#16161D';
const MUTED = '#5F6170';

// soft background + dark text for status chips and alerts (safe, warning, high risk …)
const SOFT = {
  success: { bg: '#E8F6EE', fg: '#15803D' },
  warning: { bg: '#FEF3E2', fg: '#B45309' },
  error: { bg: '#FDECEC', fg: '#B91C1C' },
  info: { bg: INDIGO_TINT, fg: INDIGO_DARK },
  secondary: { bg: INDIGO_TINT, fg: INDIGO_DARK },
};

// The whole app grows with the screen: the root font size goes from 16px (laptops, up to
// about 1440px wide) to 19px (very large monitors). Text, spacing and sizes are in rem, so
// they all follow it; phones and laptops keep the 16px look.
export const ROOT_FONT = 'clamp(16px, calc(0.3947vw + 10.32px), 19px)';

const theme = createTheme({
  // spacing(1) = 0.5rem = 8px at the laptop size, bigger on large screens
  spacing: (factor) => `${0.5 * factor}rem`,
  palette: {
    mode: 'light',
    primary: { main: INDIGO, dark: INDIGO_DARK, light: '#818CF8', contrastText: '#FFFFFF' },
    secondary: { main: '#6366F1', contrastText: '#FFFFFF' },
    background: { default: '#F7F7FB', paper: '#FFFFFF' },
    text: { primary: TEXT, secondary: MUTED },
    divider: BORDER,
    success: { main: '#15803D' }, // safe, accepted
    warning: { main: '#D97706', dark: '#B45309' }, // warning, quota nearly full
    error: { main: '#DC2626' }, // high risk, full, disapproved
    info: { main: INDIGO },
    action: { hover: '#F4F4F8' },
  },
  shape: { borderRadius: 10 },
  typography: {
    fontFamily: '"Geist", "Inter", system-ui, "Segoe UI", Roboto, Arial, sans-serif',
    h4: { fontWeight: 700, letterSpacing: '-0.03em' },
    h5: { fontWeight: 700, letterSpacing: '-0.03em', fontSize: '1.75rem' }, // page titles
    h6: { fontWeight: 700, letterSpacing: '-0.02em' },
    subtitle1: { fontWeight: 600 },
    subtitle2: { fontWeight: 600 },
    overline: { fontWeight: 600, letterSpacing: '0.06em' },
    button: { textTransform: 'none', fontWeight: 600 },
  },
  components: {
    MuiCssBaseline: {
      styleOverrides: {
        html: { fontSize: ROOT_FONT },
        body: { WebkitFontSmoothing: 'antialiased' },
        a: { color: INDIGO },
      },
    },
    MuiPaper: { styleOverrides: { root: { backgroundImage: 'none' } } },
    // floating panels (menus, the notification list) get a soft shadow
    MuiPopover: {
      styleOverrides: {
        paper: { boxShadow: '0 1px 2px rgba(22,22,29,0.06), 0 8px 24px rgba(22,22,29,0.08)' },
      },
    },
    MuiCard: {
      styleOverrides: {
        root: { border: `1px solid ${BORDER}`, borderRadius: 16, boxShadow: 'none' },
      },
    },
    MuiCardContent: {
      styleOverrides: {
        root: { padding: '1.375rem', '&:last-child': { paddingBottom: '1.375rem' } },
      },
    },
    MuiAppBar: {
      styleOverrides: { root: { backgroundColor: '#FFFFFF', boxShadow: 'none' } },
    },
    MuiButton: {
      defaultProps: { disableElevation: true },
      styleOverrides: {
        root: ({ ownerState }) => ({
          borderRadius: 10,
          ...(ownerState.size !== 'small' && {
            minHeight: '2.5rem',
            paddingLeft: '1rem',
            paddingRight: '1rem',
          }),
          // the quiet second button: grey border, dark text (coloured ones keep their colour)
          ...(ownerState.variant === 'outlined' &&
            (ownerState.color === 'primary' || ownerState.color === 'inherit') && {
              borderColor: FIELD_BORDER,
              color: TEXT,
              backgroundColor: '#FFFFFF',
              '&:hover': { borderColor: '#C4C5D0', backgroundColor: '#F4F4F8' },
            }),
        }),
        sizeLarge: { minHeight: '2.875rem', fontSize: '0.9375rem' },
      },
    },
    MuiIconButton: { styleOverrides: { root: { borderRadius: 10 } } },
    MuiOutlinedInput: {
      styleOverrides: {
        root: {
          borderRadius: 10,
          backgroundColor: '#FFFFFF',
          '& .MuiOutlinedInput-notchedOutline': { borderColor: FIELD_BORDER },
          '&:hover .MuiOutlinedInput-notchedOutline': { borderColor: '#C4C5D0' },
          '&.Mui-focused': { boxShadow: `0 0 0 3px ${alpha(INDIGO, 0.18)}` },
          // Chrome paints autofilled fields light blue; keep them white like the box
          '& input:-webkit-autofill': {
            WebkitBoxShadow: '0 0 0 100px #FFFFFF inset',
            WebkitTextFillColor: TEXT,
            caretColor: TEXT,
            borderRadius: 'inherit',
          },
        },
      },
    },
    MuiChip: {
      styleOverrides: {
        root: ({ ownerState }) => {
          const soft = SOFT[ownerState.color];
          return {
            fontWeight: 600,
            ...(ownerState.variant !== 'outlined' &&
              ownerState.color === 'default' && { backgroundColor: '#F4F4F8', color: '#3F4150' }),
            ...(ownerState.variant !== 'outlined' &&
              soft && { backgroundColor: soft.bg, color: soft.fg }),
            ...(ownerState.variant === 'outlined' &&
              ownerState.color === 'default' && { borderColor: FIELD_BORDER, color: MUTED }),
          };
        },
      },
    },
    MuiAlert: {
      styleOverrides: {
        root: ({ ownerState }) => {
          const soft = SOFT[ownerState.severity];
          return {
            borderRadius: 12,
            ...(ownerState.variant === 'standard' &&
              soft && {
                backgroundColor: soft.bg,
                color: soft.fg === INDIGO_DARK ? '#312E81' : soft.fg,
                '& .MuiAlert-icon': { color: soft.fg },
              }),
          };
        },
      },
    },
    MuiLinearProgress: {
      styleOverrides: {
        root: { borderRadius: 3, backgroundColor: '#ECECF3' },
        bar: { borderRadius: 3 },
      },
    },
    MuiTableCell: {
      styleOverrides: {
        root: ({ theme: t }) => ({
          borderColor: '#EEEEF4',
          [t.breakpoints.down('sm')]: { paddingLeft: 8, paddingRight: 8 },
        }),
        head: {
          color: MUTED,
          fontWeight: 600,
          fontSize: '0.8125rem',
          lineHeight: 1.35,
          backgroundColor: '#FAFAFC',
        },
      },
    },
    MuiTab: {
      styleOverrides: { root: { textTransform: 'none', fontWeight: 600, minHeight: '2.75rem' } },
    },
    MuiListItemButton: { styleOverrides: { root: { borderRadius: 9 } } },
    MuiMenu: {
      styleOverrides: { paper: { border: `1px solid ${BORDER}`, borderRadius: 12 } },
    },
    MuiDialog: { styleOverrides: { paper: { borderRadius: 16 } } },
    MuiTooltip: {
      styleOverrides: { tooltip: { backgroundColor: TEXT, fontSize: '0.75rem', borderRadius: 8 } },
    },
    MuiDrawer: { styleOverrides: { paper: { borderRight: `1px solid ${BORDER}` } } },
  },
});

// shared design values for the few places that draw by hand (sidebar, login panel)
export const TOKENS = { INDIGO, INDIGO_DARK, INDIGO_TINT, BORDER, TEXT, MUTED, SOFT };

export default theme;
