// Small shared pieces for the forms and pages.
import { Box, Typography } from '@mui/material';

/** Page title with an optional line under it and buttons on the right. */
export function PageHeader({ title, subtitle, actions }) {
  return (
    <Box
      sx={{
        display: 'flex',
        flexWrap: 'wrap',
        gap: 2,
        alignItems: 'flex-end',
        justifyContent: 'space-between',
      }}
    >
      <Box sx={{ minWidth: 0 }}>
        <Typography variant="h5" sx={{ fontWeight: 700 }}>
          {title}
        </Typography>
        {subtitle && (
          <Typography variant="body2" color="text.secondary">
            {subtitle}
          </Typography>
        )}
      </Box>
      {actions && <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>{actions}</Box>}
    </Box>
  );
}

/** Lines of a text box → clean list (empty lines dropped). */
export const toLines = (text) =>
  String(text || '')
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean);

/** Turn an API error code into a sentence for the user. */
export function messageFor(code, messages, fallback = 'Something went wrong. Please try again.') {
  if (!code) return fallback;
  if (messages[code]) return messages[code];
  if (code === 'network') return 'The server cannot be reached. Check your internet connection.';
  return fallback;
}
