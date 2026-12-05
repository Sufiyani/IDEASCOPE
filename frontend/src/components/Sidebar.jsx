// Menu of the dashboard frame; the items depend on the role.
import { NavLink } from 'react-router-dom';
import { Box, List, ListItemButton, ListItemIcon, ListItemText, Typography } from '@mui/material';
import HomeOutlined from '@mui/icons-material/HomeOutlined';
import GroupsOutlined from '@mui/icons-material/GroupsOutlined';
import LightbulbOutlined from '@mui/icons-material/LightbulbOutlined';
import AssessmentOutlined from '@mui/icons-material/AssessmentOutlined';
import TipsAndUpdatesOutlined from '@mui/icons-material/TipsAndUpdatesOutlined';
import ChecklistOutlined from '@mui/icons-material/ChecklistOutlined';
import DescriptionOutlined from '@mui/icons-material/DescriptionOutlined';
import LibraryBooksOutlined from '@mui/icons-material/LibraryBooksOutlined';
import UploadFileOutlined from '@mui/icons-material/UploadFileOutlined';
import RateReviewOutlined from '@mui/icons-material/RateReviewOutlined';
import PieChartOutline from '@mui/icons-material/PieChartOutlineOutlined';
import SettingsOutlined from '@mui/icons-material/SettingsOutlined';
import ManageAccountsOutlined from '@mui/icons-material/ManageAccountsOutlined';
import HistoryOutlined from '@mui/icons-material/HistoryOutlined';

export const MENUS = {
  student: [
    { to: '/', label: 'Home', icon: HomeOutlined, end: true },
    { to: '/group', label: 'My group', icon: GroupsOutlined },
    { to: '/idea', label: 'My idea', icon: LightbulbOutlined },
    { to: '/report', label: 'Readiness Report', icon: AssessmentOutlined },
    { to: '/suggestions', label: 'Suggestions', icon: TipsAndUpdatesOutlined },
    { to: '/final-scope', label: 'Final Scope', icon: ChecklistOutlined },
    { to: '/proposal', label: 'Proposal', icon: DescriptionOutlined },
  ],
  admin: [
    { to: '/', label: 'Home', icon: HomeOutlined, end: true },
    { to: '/admin/projects', label: 'Past projects', icon: LibraryBooksOutlined },
    { to: '/admin/import', label: 'Excel upload', icon: UploadFileOutlined },
    { to: '/admin/review', label: 'Review', icon: RateReviewOutlined },
    { to: '/admin/quotas', label: 'Quotas', icon: PieChartOutline },
    { to: '/admin/settings', label: 'Settings', icon: SettingsOutlined },
    { to: '/admin/users', label: 'Users', icon: ManageAccountsOutlined },
    { to: '/admin/audit', label: 'Audit log', icon: HistoryOutlined },
  ],
};

export default function Sidebar({ role, onNavigate }) {
  const items = MENUS[role] || [];
  return (
    <Box
      sx={{ height: '100%', bgcolor: 'primary.main', color: 'primary.contrastText', p: 2 }}
      component="nav"
      aria-label="Main menu"
    >
      <Typography sx={{ fontWeight: 700, fontSize: 20, px: 1 }}>IdeaScope</Typography>
      <Typography variant="caption" sx={{ px: 1, opacity: 0.7 }}>
        {role === 'admin' ? 'Admin' : 'Student'}
      </Typography>
      <List sx={{ mt: 2 }}>
        {items.map(({ to, label, icon: Icon, end }) => (
          <ListItemButton
            key={to}
            component={NavLink}
            to={to}
            end={end}
            onClick={onNavigate}
            sx={{
              borderRadius: 1,
              mb: 0.5,
              color: 'rgba(255,255,255,0.85)',
              '&.active': { bgcolor: 'rgba(255,255,255,0.16)', color: '#fff' },
              '&:hover': { bgcolor: 'rgba(255,255,255,0.08)' },
            }}
          >
            <ListItemIcon sx={{ minWidth: 36, color: 'inherit' }}>
              <Icon fontSize="small" />
            </ListItemIcon>
            <ListItemText primary={label} />
          </ListItemButton>
        ))}
      </List>
    </Box>
  );
}
