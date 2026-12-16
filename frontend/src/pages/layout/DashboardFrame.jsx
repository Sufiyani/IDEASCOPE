// The frame around every page after login: menu on the left (a drawer on phones) with the
// account at its bottom, a top bar with where you are and the notification bell, then the page.
import { useEffect, useState } from 'react';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import { AppBar, Box, Drawer, IconButton, Toolbar, Typography } from '@mui/material';
import MenuIcon from '@mui/icons-material/Menu';
import { useAuth } from '../../auth/AuthContext';
import Sidebar, { pageTitle } from '../../components/Sidebar';
import NotificationBell from '../../components/NotificationBell';
import { getMyGroup } from '../../api/groups';

// sidebar width grows with the root font size (248px on laptops)
const DRAWER = '15.5rem';

export default function DashboardFrame() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [groupName, setGroupName] = useState('');
  const isStudent = user.role !== 'admin';

  // the student's group name for the top bar; read again on each page (it changes on My group)
  useEffect(() => {
    if (!isStudent) return undefined;
    let live = true;
    getMyGroup()
      .then((g) => live && setGroupName(g.name))
      .catch(() => live && setGroupName(''));
    return () => {
      live = false;
    };
  }, [isStudent, pathname]);

  const logout = async () => {
    setMobileOpen(false);
    await signOut();
    navigate('/login', { replace: true });
  };
  const sidebar = (onNavigate) => (
    <Sidebar
      user={user}
      onNavigate={onNavigate}
      onChangePassword={() => {
        setMobileOpen(false);
        navigate('/change-password');
      }}
      onSignOut={logout}
    />
  );

  const first = isStudent ? groupName || 'Your project' : 'FYP admin';
  const title = pageTitle(user.role, pathname);

  return (
    <Box sx={{ display: 'flex', minHeight: '100vh', bgcolor: 'background.default' }}>
      <Box component="aside" sx={{ width: { md: DRAWER }, flexShrink: { md: 0 } }}>
        <Drawer
          variant="temporary"
          open={mobileOpen}
          onClose={() => setMobileOpen(false)}
          ModalProps={{ keepMounted: true }}
          sx={{ display: { xs: 'block', md: 'none' }, '& .MuiDrawer-paper': { width: DRAWER } }}
        >
          {sidebar(() => setMobileOpen(false))}
        </Drawer>
        <Drawer
          variant="permanent"
          open
          sx={{ display: { xs: 'none', md: 'block' }, '& .MuiDrawer-paper': { width: DRAWER } }}
        >
          {sidebar()}
        </Drawer>
      </Box>

      <Box sx={{ flexGrow: 1, minWidth: 0, display: 'flex', flexDirection: 'column' }}>
        <AppBar
          position="sticky"
          color="inherit"
          elevation={0}
          sx={{ borderBottom: 1, borderColor: 'divider' }}
        >
          <Toolbar
            sx={{ gap: 1.5, minHeight: { xs: '3.75rem', sm: '3.75rem' }, px: { xs: 2, md: 4 } }}
          >
            <IconButton
              aria-label="Open menu"
              edge="start"
              onClick={() => setMobileOpen(true)}
              sx={{ display: { md: 'none' } }}
            >
              <MenuIcon />
            </IconButton>
            <Box
              component="nav"
              aria-label="You are here"
              sx={{ display: 'flex', alignItems: 'center', gap: 1.25, minWidth: 0, flexGrow: 1 }}
            >
              <Typography
                noWrap
                sx={{
                  fontSize: '0.875rem',
                  color: '#6B6D7C',
                  display: { xs: 'none', sm: 'block' },
                }}
              >
                {first}
              </Typography>
              {title && (
                <>
                  <Typography
                    aria-hidden="true"
                    sx={{ color: '#C4C5D0', display: { xs: 'none', sm: 'block' } }}
                  >
                    /
                  </Typography>
                  <Typography noWrap sx={{ fontSize: '0.875rem', fontWeight: 600 }}>
                    {title}
                  </Typography>
                </>
              )}
            </Box>
            <NotificationBell />
          </Toolbar>
        </AppBar>

        <Box
          component="main"
          sx={{
            p: { xs: 2, md: 4 },
            flexGrow: 1,
            minWidth: 0,
            width: '100%',
            maxWidth: '110rem', // only very wide monitors leave a margin
            boxSizing: 'border-box',
          }}
        >
          <Outlet />
        </Box>
      </Box>
    </Box>
  );
}
