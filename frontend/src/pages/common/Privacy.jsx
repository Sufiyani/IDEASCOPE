// Privacy note: what IdeaScope stores, who sees it, and what is sent to the AI service.
// Public page (no login), linked from the login screen.
import { Link as RouterLink } from 'react-router-dom';
import { Box, Button, Card, CardContent, Typography } from '@mui/material';

const SECTIONS = [
  {
    title: 'What we store',
    items: [
      'Your account: name, roll number, e-mail (if given) and a hashed password. The password itself is never stored.',
      'Your group, your idea (text, form and uploaded idea file), the AI report, your decisions on suggestions, the Final Scope and the generated proposal files.',
      'Past project abstracts given by the department, used to find similar projects.',
    ],
  },
  {
    title: 'Who can see it',
    items: [
      'Your idea, report and proposal: only the members of your group and the FYP committee admins.',
      'Other students never see your idea. They only learn, through quota warnings, how many projects were accepted per category and SDG.',
      'Suggested defense questions are visible to the committee only.',
    ],
  },
  {
    title: 'AI processing',
    items: [
      'To analyse an idea and write the proposal, its text is sent to the Claude API (Anthropic). Only the idea, the form answers and the matching past abstracts are sent; never passwords.',
      'The AI only recommends. Every official decision is made by the FYP committee.',
    ],
  },
  {
    title: 'No tracking',
    items: [
      'No advertising, no analytics and no tracking cookies. The browser keeps only your login token so you stay signed in; it is removed when you log out.',
    ],
  },
  {
    title: 'Questions or corrections',
    items: ['Contact the FYP committee (the admin) to correct or remove your data.'],
  },
];

export default function Privacy() {
  return (
    <Box sx={{ minHeight: '100vh', bgcolor: 'background.default', px: 2, py: 4 }}>
      <Card sx={{ maxWidth: 760, mx: 'auto' }}>
        <CardContent sx={{ p: { xs: 3, sm: 4 }, display: 'grid', gap: 2.5 }}>
          <Box>
            <Typography variant="h5" sx={{ fontWeight: 700, color: 'primary.main' }}>
              IdeaScope privacy note
            </Typography>
            <Typography variant="body2" color="text.secondary">
              How your FYP data is used in this system
            </Typography>
          </Box>
          {SECTIONS.map((section) => (
            <Box key={section.title}>
              <Typography variant="subtitle1" sx={{ fontWeight: 600, mb: 0.5 }}>
                {section.title}
              </Typography>
              <Box component="ul" sx={{ m: 0, pl: 2.5, display: 'grid', gap: 0.5 }}>
                {section.items.map((item) => (
                  <Typography component="li" variant="body2" key={item}>
                    {item}
                  </Typography>
                ))}
              </Box>
            </Box>
          ))}
          <Box>
            <Button component={RouterLink} to="/">
              Back to IdeaScope
            </Button>
          </Box>
        </CardContent>
      </Card>
    </Box>
  );
}
