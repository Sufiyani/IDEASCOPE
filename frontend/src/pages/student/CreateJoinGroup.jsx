// Student: my group. Create a group (you become the leader), the leader adds members by
// roll number, members leave, the leader removes members. Students cannot add themselves
// to another group: they give their roll number to their leader.
import { useCallback, useEffect, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  IconButton,
  List,
  ListItem,
  ListItemAvatar,
  ListItemText,
  Avatar,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import PersonRemoveOutlined from '@mui/icons-material/PersonRemoveOutlined';
import StarRounded from '@mui/icons-material/StarRounded';
import { useAuth } from '../../auth/AuthContext';
import { addMember, createGroup, getMyGroup, removeMember } from '../../api/groups';
import { getSettingValue } from '../../api/settings';
import { errorCode } from '../../api/client';
import { PageHeader, TWO_COLUMNS, messageFor } from '../../components/FormFields';

const MESSAGES = {
  student_not_found:
    'No student account has this roll number. Check it, or ask the admin to create the account.',
  already_in_group: 'This student is already in a group.',
  group_full: 'The group is full.',
  not_a_student: 'Only students can be group members.',
  only_leader_adds_members: 'Only the group leader can add members.',
  group_has_proposals:
    'Members cannot change after the group has started a proposal. Ask the admin.',
  already_in_a_group: 'You are already in a group.',
  not_a_member: 'This student is not in the group.',
  roll_no_required: 'Enter a roll number.',
  forbidden: 'You are not allowed to do this.',
};

const initials = (name) =>
  String(name || '?')
    .split(' ')
    .map((p) => p[0])
    .slice(0, 2)
    .join('')
    .toUpperCase();

export default function CreateJoinGroup() {
  const { user } = useAuth();
  const [group, setGroup] = useState(null);
  const [state, setState] = useState('loading'); // loading | none | ready | error
  const [maxSize, setMaxSize] = useState(4);
  const [name, setName] = useState('');
  const [roll, setRoll] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState(null); // member to remove

  const load = useCallback(async () => {
    try {
      setGroup(await getMyGroup());
      setState('ready');
    } catch (err) {
      setState(errorCode(err) === 'no_group' ? 'none' : 'error');
    }
  }, []);

  useEffect(() => {
    load();
    getSettingValue('max_group_size', 4).then((v) => setMaxSize(Number(v) || 4));
  }, [load]);

  const run = async (action, success) => {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const out = await action();
      if (out && out.id) setGroup(out);
      if (success) setNotice(success);
      return true;
    } catch (err) {
      setError(messageFor(errorCode(err), MESSAGES));
      return false;
    } finally {
      setBusy(false);
    }
  };

  if (state === 'loading') return <CircularProgress />;
  if (state === 'error') return <Alert severity="error">Your group could not be loaded.</Alert>;

  if (state === 'none') {
    return (
      <Box sx={{ display: 'grid', gap: 2 }}>
        <PageHeader title="My group" subtitle="Your FYP group (up to 4 students)." />
        {error && <Alert severity="error">{error}</Alert>}
        <Box
          sx={{
            display: 'grid',
            gap: 2,
            gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: '1fr 1fr' },
          }}
        >
          <Card>
            <CardContent
              component="form"
              sx={{ display: 'grid', gap: 2 }}
              onSubmit={async (e) => {
                e.preventDefault();
                if (
                  await run(() => createGroup(name.trim()), 'Group created. You are the leader.')
                ) {
                  setState('ready');
                }
              }}
            >
              <Typography variant="h6">Create a group</Typography>
              <Typography variant="body2" color="text.secondary">
                You become the group leader and add the other members by their roll numbers.
              </Typography>
              <TextField
                label="Group name"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                slotProps={{ htmlInput: { maxLength: 80 } }}
              />
              <Button type="submit" variant="contained" disabled={busy || !name.trim()}>
                Create group
              </Button>
            </CardContent>
          </Card>
          <Card variant="outlined">
            <CardContent sx={{ display: 'grid', gap: 1.5 }}>
              <Typography variant="h6">Joining a group?</Typography>
              <Typography variant="body2" color="text.secondary">
                Give your roll number to your group leader. The leader adds you, and the group
                appears here.
              </Typography>
              <Chip
                label={user?.roll_no || user?.username}
                sx={{ justifySelf: 'start', fontWeight: 600 }}
              />
              <Button variant="text" sx={{ justifySelf: 'start' }} onClick={load}>
                I was added, refresh
              </Button>
            </CardContent>
          </Card>
        </Box>
      </Box>
    );
  }

  const isLeader = group.leader_id === user?.id;
  const full = group.members.length >= maxSize;

  return (
    <Box sx={{ display: 'grid', gap: 2 }}>
      <PageHeader title="My group" subtitle={`${group.name} · batch ${group.batch}`} />
      {notice && (
        <Alert severity="success" onClose={() => setNotice('')}>
          {notice}
        </Alert>
      )}
      {error && <Alert severity="error">{error}</Alert>}

      <Box sx={TWO_COLUMNS}>
        <Card>
          <CardContent sx={{ display: 'grid', gap: 1 }}>
            <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <Typography variant="h6">Members</Typography>
              <Chip
                size="small"
                label={`${group.members.length} / ${maxSize}`}
                color={full ? 'warning' : 'default'}
              />
            </Box>
            <List disablePadding>
              {group.members.map((m) => {
                const self = m.user_id === user?.id;
                const canRemove = isLeader || self;
                return (
                  <ListItem
                    key={m.user_id}
                    divider
                    secondaryAction={
                      canRemove && (
                        <Tooltip title={self ? 'Leave the group' : 'Remove from the group'}>
                          <IconButton edge="end" onClick={() => setConfirm(m)} disabled={busy}>
                            <PersonRemoveOutlined />
                          </IconButton>
                        </Tooltip>
                      )
                    }
                  >
                    <ListItemAvatar>
                      <Avatar sx={{ bgcolor: m.is_leader ? 'primary.main' : 'secondary.main' }}>
                        {initials(m.full_name)}
                      </Avatar>
                    </ListItemAvatar>
                    <ListItemText
                      primary={
                        <Box
                          component="span"
                          sx={{ display: 'inline-flex', gap: 1, alignItems: 'center' }}
                        >
                          {m.full_name}
                          {self && <Chip size="small" label="You" variant="outlined" />}
                          {m.is_leader && (
                            <Chip
                              size="small"
                              color="primary"
                              icon={<StarRounded />}
                              label="Leader"
                            />
                          )}
                        </Box>
                      }
                      secondary={m.roll_no || m.username}
                    />
                  </ListItem>
                );
              })}
            </List>
          </CardContent>
        </Card>

        {isLeader ? (
          <Card>
            <CardContent
              component="form"
              sx={{ display: 'grid', gap: 2 }}
              onSubmit={async (e) => {
                e.preventDefault();
                const value = roll.trim().toUpperCase();
                if (await run(() => addMember(group.id, value), `${value} added to the group.`))
                  setRoll('');
              }}
            >
              <Typography variant="h6">Add a member</Typography>
              <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
                <TextField
                  size="small"
                  label="Roll number"
                  placeholder="2023F-BSE-062"
                  value={roll}
                  onChange={(e) => setRoll(e.target.value)}
                  disabled={full}
                  sx={{ flex: '1 1 220px' }}
                />
                <Button type="submit" variant="contained" disabled={busy || full || !roll.trim()}>
                  Add
                </Button>
              </Box>
              {full && (
                <Typography variant="body2" color="text.secondary">
                  The group is full.
                </Typography>
              )}
            </CardContent>
          </Card>
        ) : (
          <Alert severity="info">Only the group leader adds or removes members.</Alert>
        )}
      </Box>

      <Dialog open={Boolean(confirm)} onClose={() => setConfirm(null)}>
        <DialogTitle>
          {confirm?.user_id === user?.id ? 'Leave the group?' : 'Remove member?'}
        </DialogTitle>
        <DialogContent>
          <Typography>
            {confirm?.user_id === user?.id
              ? group.members.length === 1
                ? 'You are the last member, so the group will be deleted.'
                : 'You will leave this group. Another member becomes leader if you were the leader.'
              : `${confirm?.full_name} will be removed from the group.`}
          </Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setConfirm(null)}>Cancel</Button>
          <Button
            color="error"
            variant="contained"
            onClick={async () => {
              const m = confirm;
              setConfirm(null);
              const self = m.user_id === user?.id;
              const ok = await run(
                () => removeMember(group.id, m.user_id),
                self ? 'You left the group.' : `${m.full_name} removed.`,
              );
              if (ok) {
                if (self) {
                  setGroup(null);
                  setState('none');
                } else load();
              }
            }}
          >
            {confirm?.user_id === user?.id ? 'Leave' : 'Remove'}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
