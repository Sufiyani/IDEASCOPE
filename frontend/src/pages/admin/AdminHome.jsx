// Admin home: shortcuts to the admin's main jobs.
import { useNavigate } from 'react-router-dom';
import { Box, Card, CardActionArea, CardContent, Typography } from '@mui/material';
import { useAuth } from '../../auth/AuthContext';
import { MENUS } from '../../components/Sidebar';
import { TOKENS } from '../../theme';

const HINTS = {
  '/admin/projects': 'Past projects in the knowledge base, with their AI extraction.',
  '/admin/import': 'Upload the abstracts Excel of a batch.',
  '/admin/review': 'Submitted proposals, recommendation and defense questions.',
  '/admin/quotas': 'Limits per category and SDG, and how many are accepted.',
  '/admin/settings': 'Academic year, group size, duplicate threshold, milestones.',
  '/admin/users': 'Create student and admin accounts, reset passwords.',
  '/admin/audit': 'Who did what and when: decisions, imports, settings, accounts.',
};

export default function AdminHome() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const items = MENUS.admin.filter((m) => m.to !== '/');
  return (
    <Box sx={{ display: 'grid', gap: 2 }}>
      <Box>
        <Typography variant="h5" sx={{ fontWeight: 700 }}>
          Welcome, {user.full_name.split(' ')[0]}
        </Typography>
        <Typography variant="body2" color="text.secondary">
          FYP admin{user.is_main_admin ? ' · main admin' : ''}
        </Typography>
      </Box>
      <Box
        sx={{
          display: 'grid',
          gap: 2,
          gridTemplateColumns: {
            xs: 'minmax(0, 1fr)',
            sm: 'repeat(2, minmax(0, 1fr))',
            lg: 'repeat(3, minmax(0, 1fr))',
            xl: 'repeat(4, minmax(0, 1fr))',
          },
        }}
      >
        {items.map(({ to, label, icon: Icon }) => (
          <Card key={to}>
            <CardActionArea
              onClick={() => navigate(to)}
              sx={{ height: '100%', display: 'flex', alignItems: 'flex-start' }}
            >
              <CardContent sx={{ display: 'grid', gap: 1, width: '100%' }}>
                <Box
                  sx={{
                    width: 40,
                    height: 40,
                    borderRadius: '12px',
                    bgcolor: TOKENS.INDIGO_TINT,
                    color: 'primary.main',
                    display: 'grid',
                    placeItems: 'center',
                  }}
                >
                  <Icon fontSize="small" />
                </Box>
                <Typography variant="subtitle1" sx={{ fontWeight: 600 }}>
                  {label}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  {HINTS[to]}
                </Typography>
              </CardContent>
            </CardActionArea>
          </Card>
        ))}
      </Box>
    </Box>
  );
}
