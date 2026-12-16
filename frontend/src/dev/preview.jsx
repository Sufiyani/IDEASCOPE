// Development preview of Member 1's screens with sample data: open /preview.html with
// `npm run dev`. Not part of the production build. The real menu and routes come from
// Member 2's dashboard frame; this page only stands in for it.
import React, { useState } from 'react';
import ReactDOM from 'react-dom/client';
import { Box, CssBaseline, List, ListItemButton, ListItemText, Typography } from '@mui/material';
import { ThemeProvider } from '@mui/material/styles';
import theme from '../theme';
import ReadinessReport from '../pages/student/ReadinessReport';
import Suggestions from '../pages/student/Suggestions';
import GenerateProposal from '../pages/student/GenerateProposal';
import ReviewAIPanel from '../pages/admin/ReviewAIPanel';

const SCREENS = [
  ['report', 'Readiness Report', 'Student'],
  ['suggestions', 'Suggestions', 'Student'],
  ['generate', 'Generate proposal', 'Student'],
  ['review', 'Review: AI panel', 'Admin'],
];

function Preview() {
  const [screen, setScreen] = useState(window.location.hash.slice(1) || 'report');
  const go = (key) => {
    setScreen(key);
    window.location.hash = key;
    window.scrollTo(0, 0);
  };
  return (
    <Box
      sx={{
        display: 'grid',
        gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: '230px minmax(0, 1fr)' },
        gridTemplateRows: { xs: 'auto 1fr', md: '1fr' },
        minHeight: '100vh',
      }}
    >
      <Box component="nav" sx={{ bgcolor: 'primary.main', color: 'primary.contrastText', p: 2 }}>
        <Typography sx={{ fontWeight: 700, fontSize: '1.125rem', mb: 0.5 }}>IdeaScope</Typography>
        <Typography variant="caption" sx={{ opacity: 0.7 }}>
          Screen preview · sample data
        </Typography>
        <List dense sx={{ mt: 2, display: { xs: 'flex', md: 'block' }, flexWrap: 'wrap' }}>
          {SCREENS.map(([key, label, role]) => (
            <ListItemButton
              key={key}
              selected={screen === key}
              onClick={() => go(key)}
              sx={{
                borderRadius: 1,
                color: 'inherit',
                '&.Mui-selected': { bgcolor: 'rgba(255,255,255,0.16)' },
              }}
            >
              <ListItemText
                primary={label}
                secondary={role}
                slotProps={{ secondary: { sx: { color: 'rgba(255,255,255,0.6)' } } }}
              />
            </ListItemButton>
          ))}
        </List>
      </Box>
      <Box component="main" sx={{ p: { xs: 2, md: 3 }, minWidth: 0 }}>
        {screen === 'report' && (
          <ReadinessReport proposalId={1} onOpenSuggestions={() => go('suggestions')} />
        )}
        {screen === 'suggestions' && (
          <Suggestions proposalId={1} onContinue={() => go('generate')} />
        )}
        {screen === 'generate' && (
          <GenerateProposal proposalId={1} proposalStatus="scope_confirmed" />
        )}
        {screen === 'review' && <ReviewAIPanel proposalId={1} />}
      </Box>
    </Box>
  );
}

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <Preview />
    </ThemeProvider>
  </React.StrictMode>,
);
