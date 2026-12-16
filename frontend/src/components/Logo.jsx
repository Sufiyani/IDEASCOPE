// IdeaScope logo: indigo square with a magnifier, and the name next to it.
import { Box, Typography } from '@mui/material';

export function LogoMark({ size = 30 }) {
  return (
    <Box
      sx={{
        width: size,
        height: size,
        borderRadius: `${Math.round(size * 0.3)}px`,
        bgcolor: 'primary.main',
        display: 'grid',
        placeItems: 'center',
        flex: 'none',
      }}
    >
      <svg
        width={size * 0.54}
        height={size * 0.54}
        viewBox="0 0 24 24"
        fill="none"
        stroke="#FFFFFF"
        strokeWidth="2.6"
        strokeLinecap="round"
        aria-hidden="true"
      >
        <circle cx="11" cy="11" r="6.5" />
        <path d="M16 16l4.5 4.5" />
      </svg>
    </Box>
  );
}

export default function Logo({ size = 30, fontSize = '1.0625rem' }) {
  return (
    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.25 }}>
      <LogoMark size={size} />
      <Typography
        sx={{ fontSize, fontWeight: 700, letterSpacing: '-0.02em', color: 'text.primary' }}
      >
        IdeaScope
      </Typography>
    </Box>
  );
}
