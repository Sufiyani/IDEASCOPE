// Bell in the top bar: unread count, the newest messages, mark as read, open the link.
// Checks for new messages every 30 seconds while the page is open.
import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Badge,
  Box,
  Button,
  Divider,
  IconButton,
  Menu,
  MenuItem,
  Tooltip,
  Typography,
} from '@mui/material';
import NotificationsNoneOutlined from '@mui/icons-material/NotificationsNoneOutlined';
import { getNotifications, markAllRead, markRead } from '../api/notifications';

const POLL_MS = 30000;

const ago = (iso) => {
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return 'just now';
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return new Date(iso).toLocaleDateString();
};

export default function NotificationBell() {
  const navigate = useNavigate();
  const [data, setData] = useState({ unread: 0, items: [] });
  const [anchor, setAnchor] = useState(null);

  const load = useCallback(() => {
    getNotifications()
      .then(setData)
      .catch(() => {});
  }, []);

  useEffect(() => {
    load();
    const t = setInterval(load, POLL_MS);
    return () => clearInterval(t);
  }, [load]);

  const open = async (n) => {
    setAnchor(null);
    if (!n.read_at) {
      try {
        await markRead(n.id);
      } catch {
        /* still open the link */
      }
      load();
    }
    if (n.link) navigate(n.link);
  };

  return (
    <>
      <Tooltip title="Notifications">
        <IconButton
          aria-label="Notifications"
          onClick={(e) => setAnchor(e.currentTarget)}
          sx={{
            width: '2.5rem',
            height: '2.5rem',
            border: 1,
            borderColor: 'divider',
            color: '#3F4150',
          }}
        >
          <Badge badgeContent={data.unread} color="error" max={99}>
            <NotificationsNoneOutlined sx={{ fontSize: '1.25rem' }} />
          </Badge>
        </IconButton>
      </Tooltip>
      <Menu
        anchorEl={anchor}
        open={Boolean(anchor)}
        onClose={() => setAnchor(null)}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }}
        transformOrigin={{ vertical: 'top', horizontal: 'right' }}
        slotProps={{ paper: { sx: { width: 360, maxWidth: 'calc(100vw - 32px)' } } }}
      >
        <Box
          sx={{
            px: 2,
            py: 1,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
          }}
        >
          <Typography variant="subtitle2">Notifications</Typography>
          {data.unread > 0 && (
            <Button
              size="small"
              onClick={async () => {
                await markAllRead().catch(() => {});
                load();
              }}
            >
              Mark all as read
            </Button>
          )}
        </Box>
        <Divider />
        {data.items.length === 0 && (
          <MenuItem disabled>
            <Typography variant="body2">No notifications yet.</Typography>
          </MenuItem>
        )}
        {data.items.slice(0, 10).map((n) => (
          <MenuItem
            key={n.id}
            onClick={() => open(n)}
            sx={{ whiteSpace: 'normal', alignItems: 'flex-start', gap: 1, py: 1.25 }}
          >
            <Box
              sx={{
                mt: 0.75,
                width: 8,
                height: 8,
                borderRadius: '50%',
                flexShrink: 0,
                bgcolor: n.read_at ? 'transparent' : 'primary.main',
              }}
            />
            <Box sx={{ minWidth: 0 }}>
              <Typography variant="body2" sx={{ fontWeight: n.read_at ? 400 : 600 }}>
                {n.title}
              </Typography>
              {n.body && (
                <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>
                  {n.body}
                </Typography>
              )}
              <Typography variant="caption" color="text.secondary">
                {ago(n.created_at)}
              </Typography>
            </Box>
          </MenuItem>
        ))}
      </Menu>
    </>
  );
}
