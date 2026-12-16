// Shown for an address that does not exist (inside the dashboard after login).
import { Link as RouterLink } from 'react-router-dom';
import { Box, Button, Typography } from '@mui/material';
import SearchOffOutlined from '@mui/icons-material/SearchOffOutlined';

export default function NotFound() {
  return (
    <Box sx={{ display: 'grid', justifyItems: 'center', gap: 2, py: 8, textAlign: 'center' }}>
      <SearchOffOutlined sx={{ fontSize: '3.5rem', color: 'text.secondary' }} />
      <Typography variant="h5" sx={{ fontWeight: 700 }}>
        Page not found
      </Typography>
      <Typography color="text.secondary" sx={{ maxWidth: 420 }}>
        This address does not exist or was moved. Use the menu, or go back to your home page.
      </Typography>
      <Button variant="contained" component={RouterLink} to="/">
        Go to home
      </Button>
    </Box>
  );
}
