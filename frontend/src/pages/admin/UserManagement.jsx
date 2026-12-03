// Admin: student and admin accounts. Create one, add many students at once (paste a
// list), reset a password, deactivate (main admin only). Temporary passwords are shown
// once, with copy and CSV download, because the backend never shows them again.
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
  LinearProgress,
  Menu,
  MenuItem,
  Pagination,
  Tab,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Tabs,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import PersonAddAlt1Outlined from '@mui/icons-material/PersonAddAlt1Outlined';
import GroupAddOutlined from '@mui/icons-material/GroupAddOutlined';
import MoreVert from '@mui/icons-material/MoreVert';
import ContentCopyOutlined from '@mui/icons-material/ContentCopyOutlined';
import { useAuth } from '../../auth/AuthContext';
import { createUser, listUsers, resetPassword, setUserActive } from '../../api/users';
import { errorCode } from '../../api/client';
import { PageHeader, messageFor } from '../../components/FormFields';

const PAGE_SIZE = 20;
const ROLL_NO = /^\d{4}[FS]-[A-Z]{2,4}-\d{2,4}$/;

const MESSAGES = {
  roll_no_already_exists: 'A student with this roll number already exists.',
  username_already_exists: 'This username is already taken.',
  email_already_exists: 'This e-mail is already used by another account.',
  roll_no_required_for_student: 'A student needs a roll number.',
  username_required_for_admin: 'An admin needs a username.',
  main_admin_protected: 'The main admin cannot be changed here.',
  only_main_admin_resets_admins: 'Only the main admin can reset another admin’s password.',
  use_change_password: 'Change your own password from the account menu.',
  forbidden: 'Only the main admin can do this.',
  validation_error: 'Please check the fields.',
};

function statusChip(u) {
  if (!u.is_active) return <Chip size="small" label="Deactivated" />;
  if (u.locked_until && new Date(u.locked_until) > new Date())
    return <Chip size="small" color="error" label="Locked" />;
  if (u.must_change_password)
    return <Chip size="small" color="warning" variant="outlined" label="Must set password" />;
  return <Chip size="small" color="success" variant="outlined" label="Active" />;
}

const when = (iso) => (iso ? new Date(iso).toLocaleString() : 'Never');

function downloadCsv(rows) {
  const lines = ['roll_no_or_username,name,temporary_password'].concat(
    rows.map((r) =>
      [r.login, r.name, r.password].map((v) => `"${String(v).replace(/"/g, '""')}"`).join(','),
    ),
  );
  const url = URL.createObjectURL(new Blob([lines.join('\n')], { type: 'text/csv' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = 'ideascope_temporary_passwords.csv';
  a.click();
  URL.revokeObjectURL(url);
}

/** Shows temporary passwords once (one or many accounts). */
function PasswordsDialog({ rows, onClose }) {
  const [copied, setCopied] = useState(false);
  if (!rows) return null;
  const copyAll = async () => {
    const text = rows.map((r) => `${r.login}\t${r.name}\t${r.password}`).join('\n');
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  };
  return (
    <Dialog open onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>Temporary passwords</DialogTitle>
      <DialogContent sx={{ display: 'grid', gap: 2 }}>
        <Alert severity="warning">
          Shown only now. Give each person their own password; they must choose a new one at their
          first login.
        </Alert>
        <TableContainer>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Login</TableCell>
                <TableCell>Name</TableCell>
                <TableCell>Temporary password</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {rows.map((r) => (
                <TableRow key={r.login}>
                  <TableCell>{r.login}</TableCell>
                  <TableCell>{r.name}</TableCell>
                  <TableCell sx={{ fontFamily: 'monospace' }}>{r.password}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      </DialogContent>
      <DialogActions>
        <Button startIcon={<ContentCopyOutlined />} onClick={copyAll}>
          {copied ? 'Copied' : 'Copy all'}
        </Button>
        <Button onClick={() => downloadCsv(rows)}>Download CSV</Button>
        <Button variant="contained" onClick={onClose}>
          Done
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function CreateDialog({ role, onClose, onCreated }) {
  const [form, setForm] = useState({ full_name: '', roll_no: '', username: '', email: '' });
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const isStudent = role === 'student';
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setError('');
    const rollNo = form.roll_no.trim().toUpperCase();
    if (isStudent && !ROLL_NO.test(rollNo)) {
      setError('Roll number format: 2023F-BSE-062');
      return;
    }
    setBusy(true);
    try {
      const body = { full_name: form.full_name.trim(), role, email: form.email.trim() || null };
      if (isStudent) body.roll_no = rollNo;
      else body.username = form.username.trim();
      const res = await createUser(body);
      onCreated([
        {
          login: res.user.roll_no || res.user.username,
          name: res.user.full_name,
          password: res.temporary_password,
        },
      ]);
    } catch (err) {
      setError(messageFor(errorCode(err), MESSAGES));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog open onClose={onClose} maxWidth="xs" fullWidth>
      <Box component="form" onSubmit={submit}>
        <DialogTitle>{isStudent ? 'Add a student' : 'Add an admin'}</DialogTitle>
        <DialogContent sx={{ display: 'grid', gap: 2, pt: '8px !important' }}>
          {error && <Alert severity="error">{error}</Alert>}
          <TextField
            label="Full name"
            required
            value={form.full_name}
            onChange={set('full_name')}
            autoFocus
          />
          {isStudent ? (
            <TextField
              label="Roll number"
              required
              placeholder="2023F-BSE-062"
              value={form.roll_no}
              onChange={set('roll_no')}
              helperText="The roll number is also the login name."
            />
          ) : (
            <TextField label="Username" required value={form.username} onChange={set('username')} />
          )}
          <TextField
            label="E-mail (optional)"
            type="email"
            value={form.email}
            onChange={set('email')}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={onClose}>Cancel</Button>
          <Button type="submit" variant="contained" disabled={busy}>
            Create
          </Button>
        </DialogActions>
      </Box>
    </Dialog>
  );
}

/** Paste "roll number, full name" lines; accounts are created one after another. */
function BulkDialog({ onClose, onDone }) {
  const [text, setText] = useState('');
  const [progress, setProgress] = useState(null);
  const [failures, setFailures] = useState([]);

  const parse = () =>
    text
      .split('\n')
      .map((line) => line.trim())
      .filter(Boolean)
      .map((line) => {
        const [roll, ...rest] = line.split(/[,\t;]/);
        return { roll_no: (roll || '').trim().toUpperCase(), full_name: rest.join(' ').trim() };
      });

  const rows = parse();
  const bad = rows.filter((r) => !ROLL_NO.test(r.roll_no) || !r.full_name);

  const run = async () => {
    const created = [];
    const failed = [];
    setProgress(0);
    for (let i = 0; i < rows.length; i += 1) {
      const r = rows[i];
      try {
        const res = await createUser({ ...r, role: 'student' });
        created.push({
          login: res.user.roll_no,
          name: res.user.full_name,
          password: res.temporary_password,
        });
      } catch (err) {
        failed.push(`${r.roll_no}: ${messageFor(errorCode(err), MESSAGES)}`);
      }
      setProgress(Math.round(((i + 1) / rows.length) * 100));
    }
    setFailures(failed);
    if (created.length) onDone(created, failed);
    else setProgress(null);
  };

  return (
    <Dialog open onClose={progress === null ? onClose : undefined} maxWidth="sm" fullWidth>
      <DialogTitle>Add many students</DialogTitle>
      <DialogContent sx={{ display: 'grid', gap: 2, pt: '8px !important' }}>
        <Typography variant="body2" color="text.secondary">
          One student per line: roll number, then full name (comma or tab between them). You can
          paste two columns straight from Excel.
        </Typography>
        <TextField
          multiline
          minRows={8}
          placeholder={'2023F-BSE-062, Ali Ahmed\n2023F-BSE-063, Sara Khan'}
          value={text}
          onChange={(e) => setText(e.target.value)}
          disabled={progress !== null}
        />
        {rows.length > 0 && (
          <Typography variant="body2">
            {rows.length} student(s)
            {bad.length === 0 && ' · ready'}
          </Typography>
        )}
        {bad.length > 0 && (
          <Alert severity="warning">
            {bad.length} line(s) need fixing. Each line needs the roll number, a comma (or tab),
            then the full name.
            <Box component="ul" sx={{ m: 0, mt: 0.5, pl: 2.5 }}>
              {bad.slice(0, 8).map((b, i) => (
                <li key={i}>
                  {b.roll_no || '(empty)'}:{' '}
                  {!ROLL_NO.test(b.roll_no)
                    ? 'roll number should look like 2023F-BSE-062'
                    : 'name missing'}
                </li>
              ))}
              {bad.length > 8 && <li>… and {bad.length - 8} more</li>}
            </Box>
          </Alert>
        )}
        {progress !== null && <LinearProgress variant="determinate" value={progress} />}
        {failures.length > 0 && (
          <Alert severity="warning">
            Not created:
            <br />
            {failures.join('; ')}
          </Alert>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={progress !== null && progress < 100}>
          Cancel
        </Button>
        <Button
          variant="contained"
          onClick={run}
          disabled={!rows.length || bad.length > 0 || progress !== null}
        >
          Create {rows.length || ''} accounts
        </Button>
      </DialogActions>
    </Dialog>
  );
}

export default function UserManagement() {
  const { user: me } = useAuth();
  const [tab, setTab] = useState('student');
  const [q, setQ] = useState('');
  const [page, setPage] = useState(1);
  const [result, setResult] = useState({ items: [], total: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [dialog, setDialog] = useState(null); // 'student' | 'admin' | 'bulk'
  const [passwords, setPasswords] = useState(null);
  const [menu, setMenu] = useState(null); // { anchor, user }
  const [confirmReset, setConfirmReset] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const params = { page, page_size: PAGE_SIZE };
      if (tab !== 'all') params.role = tab;
      if (q.trim()) params.q = q.trim();
      setResult(await listUsers(params));
    } catch (err) {
      setError(messageFor(errorCode(err), MESSAGES, 'The accounts could not be loaded.'));
    } finally {
      setLoading(false);
    }
  }, [tab, q, page]);

  useEffect(() => {
    const t = setTimeout(load, 250); // wait for typing to stop
    return () => clearTimeout(t);
  }, [load]);

  const created = (rows, failed = []) => {
    setDialog(null);
    setPasswords(rows);
    setNotice(
      `${rows.length} account(s) created.` +
        (failed.length ? ` ${failed.length} not created.` : ''),
    );
    load();
  };

  const doReset = async (u) => {
    setMenu(null);
    setNotice('');
    setError('');
    try {
      const res = await resetPassword(u.id);
      setPasswords([
        { login: u.roll_no || u.username, name: u.full_name, password: res.temporary_password },
      ]);
      load();
    } catch (err) {
      setError(messageFor(errorCode(err), MESSAGES));
    }
  };

  const doActive = async (u) => {
    setMenu(null);
    setError('');
    try {
      await setUserActive(u.id, !u.is_active);
      setNotice(`${u.full_name} is now ${u.is_active ? 'deactivated' : 'active'}.`);
      load();
    } catch (err) {
      setError(messageFor(errorCode(err), MESSAGES));
    }
  };

  const pages = Math.max(1, Math.ceil(result.total / PAGE_SIZE));

  return (
    <Box sx={{ display: 'grid', gap: 2 }}>
      <PageHeader
        title="Users"
        subtitle="Student and admin accounts. Students log in with their roll number."
        actions={
          <>
            <Button
              variant="contained"
              startIcon={<PersonAddAlt1Outlined />}
              onClick={() => setDialog('student')}
            >
              Add student
            </Button>
            <Button
              variant="outlined"
              startIcon={<GroupAddOutlined />}
              onClick={() => setDialog('bulk')}
            >
              Add many students
            </Button>
            <Button onClick={() => setDialog('admin')}>Add admin</Button>
          </>
        }
      />
      {notice && (
        <Alert severity="success" onClose={() => setNotice('')}>
          {notice}
        </Alert>
      )}
      {error && <Alert severity="error">{error}</Alert>}

      <Card>
        <CardContent sx={{ display: 'grid', gap: 2 }}>
          <Box
            sx={{
              display: 'flex',
              flexWrap: 'wrap',
              gap: 2,
              alignItems: 'center',
              justifyContent: 'space-between',
            }}
          >
            <Tabs
              value={tab}
              onChange={(_, v) => {
                setTab(v);
                setPage(1);
              }}
            >
              <Tab value="student" label="Students" />
              <Tab value="admin" label="Admins" />
              <Tab value="all" label="All" />
            </Tabs>
            <TextField
              size="small"
              placeholder="Search name, roll number, e-mail"
              value={q}
              onChange={(e) => {
                setQ(e.target.value);
                setPage(1);
              }}
              sx={{ minWidth: { xs: '100%', sm: 280 } }}
            />
          </Box>
          {loading && <LinearProgress />}
          <TableContainer sx={{ overflowX: 'auto' }}>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Name</TableCell>
                  <TableCell>Login</TableCell>
                  <TableCell>Role</TableCell>
                  <TableCell>Status</TableCell>
                  <TableCell>Last login</TableCell>
                  <TableCell align="right" />
                </TableRow>
              </TableHead>
              <TableBody>
                {result.items.map((u) => (
                  <TableRow key={u.id} hover>
                    <TableCell>
                      {u.full_name}
                      {u.email && (
                        <Typography
                          variant="caption"
                          color="text.secondary"
                          sx={{ display: 'block' }}
                        >
                          {u.email}
                        </Typography>
                      )}
                    </TableCell>
                    <TableCell sx={{ whiteSpace: 'nowrap' }}>{u.roll_no || u.username}</TableCell>
                    <TableCell>
                      {u.is_main_admin ? 'Main admin' : u.role === 'admin' ? 'Admin' : 'Student'}
                    </TableCell>
                    <TableCell>{statusChip(u)}</TableCell>
                    <TableCell sx={{ whiteSpace: 'nowrap' }}>{when(u.last_login_at)}</TableCell>
                    <TableCell align="right">
                      {!u.is_main_admin && u.id !== me?.id && (
                        <Tooltip title="Actions">
                          <IconButton
                            size="small"
                            onClick={(e) => setMenu({ anchor: e.currentTarget, user: u })}
                          >
                            <MoreVert fontSize="small" />
                          </IconButton>
                        </Tooltip>
                      )}
                    </TableCell>
                  </TableRow>
                ))}
                {!loading && result.items.length === 0 && (
                  <TableRow>
                    <TableCell colSpan={6}>
                      <Typography color="text.secondary" sx={{ py: 2, textAlign: 'center' }}>
                        No accounts found.
                      </Typography>
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          </TableContainer>
          <Box
            sx={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              flexWrap: 'wrap',
              gap: 1,
            }}
          >
            <Typography variant="body2" color="text.secondary">
              {result.total} account(s)
            </Typography>
            {pages > 1 && <Pagination count={pages} page={page} onChange={(_, p) => setPage(p)} />}
          </Box>
        </CardContent>
      </Card>

      <Menu anchorEl={menu?.anchor} open={Boolean(menu)} onClose={() => setMenu(null)}>
        <MenuItem
          onClick={() => {
            setConfirmReset(menu.user);
            setMenu(null);
          }}
        >
          Reset password
        </MenuItem>
        {me?.is_main_admin && (
          <MenuItem onClick={() => doActive(menu.user)}>
            {menu?.user.is_active ? 'Deactivate account' : 'Activate account'}
          </MenuItem>
        )}
      </Menu>

      {(dialog === 'student' || dialog === 'admin') && (
        <CreateDialog role={dialog} onClose={() => setDialog(null)} onCreated={created} />
      )}
      {dialog === 'bulk' && <BulkDialog onClose={() => setDialog(null)} onDone={created} />}
      <PasswordsDialog rows={passwords} onClose={() => setPasswords(null)} />
      <Dialog open={Boolean(confirmReset)} onClose={() => setConfirmReset(null)}>
        <DialogTitle>Reset the password of {confirmReset?.full_name}?</DialogTitle>
        <DialogContent>
          <Typography>
            A new temporary password is made and the old one stops working at once. Use this only
            when the person forgot their password or never received the first one.
          </Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setConfirmReset(null)}>Cancel</Button>
          <Button
            variant="contained"
            onClick={() => {
              const u = confirmReset;
              setConfirmReset(null);
              doReset(u);
            }}
          >
            Reset password
          </Button>
        </DialogActions>
      </Dialog>
      {loading && !result.items.length && (
        <Box sx={{ display: 'grid', placeItems: 'center' }}>
          <CircularProgress size={24} />
        </Box>
      )}
    </Box>
  );
}
