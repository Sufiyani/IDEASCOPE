// Menu of the dashboard frame; the items depend on the role. At the bottom: the signed-in
// user, with the account menu (change password, sign out).
import { useState } from 'react';
import { NavLink } from 'react-router-dom';
import {
  Avatar,
  Box,
  ButtonBase,
  Divider,
  IconButton,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Menu,
  MenuItem,
  Tooltip,
  Typography,
} from '@mui/material';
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
import LockReset from '@mui/icons-material/LockReset';
import Logout from '@mui/icons-material/Logout';
import Logo from './Logo';
import { TOKENS } from '../theme';

export const MENUS = {
  student: [
    { to: '/', label: 'Home', icon: HomeOutlined, end: true },
    { to: '/group', label: 'My group', icon: GroupsOutlined },
    { to: '/idea', label: 'My idea', icon: LightbulbOutlined },
    { to: '/report', label: 'Readiness report', icon: AssessmentOutlined },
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

const OTHER_PAGES = { '/change-password': 'Change password' };

/** Name of the page at `pathname`, for the top bar (longest matching menu address). */
export function pageTitle(role, pathname) {
  if (OTHER_PAGES[pathname]) return OTHER_PAGES[pathname];
  const match = (MENUS[role] || [])
    .filter(({ to }) => (to === '/' ? pathname === '/' : pathname.startsWith(to)))
    .sort((a, b) => b.to.length - a.to.length)[0];
  return match?.label || '';
}

export const initials = (name = '') =>
  name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('');

function Account({ user, onChangePassword, onSignOut }) {
  const [anchor, setAnchor] = useState(null);
  return (
    <Box
      sx={{
        mt: 'auto',
        pt: 1.5,
        borderTop: 1,
        borderColor: 'divider',
        display: 'flex',
        alignItems: 'center',
        gap: 0.5,
      }}
    >
      <ButtonBase
        aria-label="Account menu"
        onClick={(e) => setAnchor(e.currentTarget)}
        sx={{
          flex: 1,
          minWidth: 0,
          justifyContent: 'flex-start',
          gap: 1.25,
          p: 1,
          borderRadius: '9px',
          textAlign: 'left',
          '&:hover': { bgcolor: 'action.hover' },
        }}
      >
        <Avatar
          sx={{
            width: '2.25rem',
            height: '2.25rem',
            fontSize: '0.8125rem',
            fontWeight: 700,
            bgcolor: '#E0E3FF',
            color: 'primary.dark',
          }}
        >
          {initials(user.full_name)}
        </Avatar>
        <Box sx={{ minWidth: 0 }}>
          <Typography noWrap sx={{ fontSize: '0.875rem', fontWeight: 600 }}>
            {user.full_name}
          </Typography>
          <Typography noWrap sx={{ fontSize: '0.75rem', color: 'text.secondary' }}>
            {user.role === 'admin'
              ? user.is_main_admin
                ? 'Main admin'
                : 'Admin'
              : user.roll_no || user.username}
          </Typography>
        </Box>
      </ButtonBase>
      <Tooltip title="Sign out">
        <IconButton aria-label="Sign out" onClick={onSignOut} sx={{ color: 'text.secondary' }}>
          <Logout fontSize="small" />
        </IconButton>
      </Tooltip>
      <Menu
        anchorEl={anchor}
        open={Boolean(anchor)}
        onClose={() => setAnchor(null)}
        anchorOrigin={{ vertical: 'top', horizontal: 'left' }}
        transformOrigin={{ vertical: 'bottom', horizontal: 'left' }}
      >
        <MenuItem disabled sx={{ opacity: '1 !important' }}>
          <Typography variant="body2">{user.username}</Typography>
        </MenuItem>
        <Divider />
        <MenuItem
          onClick={() => {
            setAnchor(null);
            onChangePassword();
          }}
        >
          <ListItemIcon>
            <LockReset fontSize="small" />
          </ListItemIcon>
          Change password
        </MenuItem>
        <MenuItem
          onClick={() => {
            setAnchor(null);
            onSignOut();
          }}
        >
          <ListItemIcon>
            <Logout fontSize="small" />
          </ListItemIcon>
          Sign out
        </MenuItem>
      </Menu>
    </Box>
  );
}

export default function Sidebar({ user, onNavigate, onChangePassword, onSignOut }) {
  const items = MENUS[user.role] || [];
  return (
    <Box
      component="nav"
      aria-label="Main menu"
      sx={{
        height: '100%',
        bgcolor: 'background.paper',
        px: 1.75,
        py: 2.5,
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      <Box sx={{ px: 1, pb: 2.5, display: 'flex', alignItems: 'center', gap: 1 }}>
        <Logo />
        {user.role === 'admin' && (
          <Box
            component="span"
            sx={{
              ml: 'auto',
              px: 1,
              py: 0.25,
              borderRadius: 999,
              bgcolor: TOKENS.INDIGO_TINT,
              color: 'primary.dark',
              fontSize: '0.6875rem',
              fontWeight: 600,
            }}
          >
            Admin
          </Box>
        )}
      </Box>
      <Typography
        sx={{
          px: 1.25,
          pb: 0.75,
          fontSize: '0.6875rem',
          fontWeight: 600,
          letterSpacing: '0.06em',
          color: '#6B6D7C',
        }}
      >
        {user.role === 'admin' ? 'FYP ADMIN' : 'YOUR PROJECT'}
      </Typography>
      <List disablePadding sx={{ display: 'grid', gap: 0.25 }}>
        {items.map(({ to, label, icon: Icon, end }) => (
          <ListItemButton
            key={to}
            component={NavLink}
            to={to}
            end={end}
            onClick={onNavigate}
            sx={{
              minHeight: '2.75rem',
              px: 1.25,
              py: 0,
              color: '#3F4150',
              '&:hover': { bgcolor: 'action.hover' },
              '&.active': { bgcolor: TOKENS.INDIGO_TINT, color: 'primary.dark' },
              '&.active .MuiListItemText-primary': { fontWeight: 600 },
            }}
          >
            <ListItemIcon sx={{ minWidth: '2.25rem', color: 'inherit' }}>
              <Icon sx={{ fontSize: '1.25rem' }} />
            </ListItemIcon>
            <ListItemText
              primary={label}
              slotProps={{ primary: { sx: { fontSize: '0.9375rem', fontWeight: 500 } } }}
            />
          </ListItemButton>
        ))}
      </List>
      <Account user={user} onChangePassword={onChangePassword} onSignOut={onSignOut} />
    </Box>
  );
}
