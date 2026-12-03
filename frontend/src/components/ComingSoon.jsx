// Temporary page for Phase 1 screens that are planned but not built yet.
import { Alert, Box, Typography } from '@mui/material';

export default function ComingSoon({ title, what }) {
  return (
    <Box sx={{ display: 'grid', gap: 2, maxWidth: 720 }}>
      <Typography variant="h5" sx={{ fontWeight: 700 }}>
        {title}
      </Typography>
      <Alert severity="info">This screen is being built. {what}</Alert>
    </Box>
  );
}
