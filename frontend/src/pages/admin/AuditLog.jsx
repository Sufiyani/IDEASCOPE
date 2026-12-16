// Admin: who did what and when (decisions, submissions, accounts, imports, settings…).
import { useCallback, useEffect, useState } from 'react';
import {
  Alert,
  Box,
  Card,
  CardContent,
  Chip,
  LinearProgress,
  MenuItem,
  Pagination,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  Typography,
  useMediaQuery,
} from '@mui/material';
import { getAuditLogs } from '../../api/notifications';
import { PageHeader } from '../../components/FormFields';

const PAGE_SIZE = 50;
const FILTERS = [
  ['', 'Everything'],
  ['decision.', 'Committee decisions'],
  ['proposal.', 'Proposal submissions'],
  ['project_record.', 'Project Records'],
  ['user.', 'Accounts and passwords'],
  ['abstracts.', 'Past projects and imports'],
  ['quota.', 'Quotas'],
  ['settings.', 'Settings'],
];

const ACTION_TEXT = {
  'proposal.submitted': 'Proposal submitted',
  'decision.recorded': 'Decision recorded',
  'decision.corrected': 'Decision corrected',
  'project_record.saved': 'Project Record saved',
  'project_record.removed': 'Project Record removed',
  'user.created': 'Account created',
  'user.updated': 'Account changed',
  'user.password_reset': 'Password reset',
  'user.password_changed': 'Password changed',
  'abstracts.imported': 'Excel imported',
  'abstracts.batch_hidden': 'Batch hidden from AI',
  'abstracts.batch_shown': 'Batch shown to AI',
  'abstracts.batch_deleted': 'Batch deleted',
  'abstracts.deleted': 'Past project deleted',
  'quota.created': 'Quota set',
  'quota.updated': 'Quota changed',
  'settings.updated': 'Setting changed',
};

function details(d) {
  if (!d || typeof d !== 'object') return '';
  return Object.entries(d)
    .filter(([, v]) => v !== null && v !== '' && !(Array.isArray(v) && !v.length))
    .map(([k, v]) => `${k.replace(/_/g, ' ')}: ${typeof v === 'object' ? JSON.stringify(v) : v}`)
    .join(' · ');
}

export default function AuditLog() {
  const phone = useMediaQuery((t) => t.breakpoints.down('sm'), { noSsr: true });
  const [action, setAction] = useState('');
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ items: [], total: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setData(await getAuditLogs({ page, page_size: PAGE_SIZE, ...(action ? { action } : {}) }));
      setError('');
    } catch {
      setError('The audit log could not be loaded.');
    } finally {
      setLoading(false);
    }
  }, [action, page]);

  useEffect(() => {
    load();
  }, [load]);

  const pages = Math.max(1, Math.ceil(data.total / PAGE_SIZE));

  return (
    <Box sx={{ display: 'grid', gap: 2 }}>
      <PageHeader
        title="Audit log"
        subtitle="Every important action, with who did it and when. Entries cannot be changed or deleted."
        actions={
          <TextField
            select
            size="small"
            label="Show"
            value={action}
            onChange={(e) => {
              setAction(e.target.value);
              setPage(1);
            }}
            sx={{ minWidth: 230 }}
          >
            {FILTERS.map(([value, label]) => (
              <MenuItem key={value || 'all'} value={value}>
                {label}
              </MenuItem>
            ))}
          </TextField>
        }
      />
      {error && <Alert severity="error">{error}</Alert>}
      <Card>
        <CardContent sx={{ display: 'grid', gap: 1 }}>
          {loading && <LinearProgress />}
          {/* phones: one block per entry; wider screens: the table */}
          {phone && (
            <Box sx={{ display: 'grid' }}>
              {data.items.map((i) => (
                <Box
                  key={i.id}
                  sx={{
                    py: 1.5,
                    borderBottom: 1,
                    borderColor: 'divider',
                    display: 'grid',
                    gap: 0.5,
                  }}
                >
                  <Box sx={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 1 }}>
                    <Chip
                      size="small"
                      variant="outlined"
                      label={ACTION_TEXT[i.action] || i.action}
                    />
                    {i.target_id && (
                      <Typography variant="caption" color="text.secondary">
                        {i.target_type} #{i.target_id}
                      </Typography>
                    )}
                  </Box>
                  {details(i.details) && (
                    <Typography
                      variant="body2"
                      color="text.secondary"
                      sx={{ overflowWrap: 'anywhere' }}
                    >
                      {details(i.details)}
                    </Typography>
                  )}
                  <Typography variant="caption" color="text.secondary">
                    {i.actor}
                    {i.actor_login ? ` (${i.actor_login})` : ''} ·{' '}
                    {new Date(i.created_at).toLocaleString()}
                  </Typography>
                </Box>
              ))}
              {!loading && data.items.length === 0 && (
                <Typography color="text.secondary" sx={{ py: 2, textAlign: 'center' }}>
                  Nothing recorded yet.
                </Typography>
              )}
            </Box>
          )}
          {!phone && (
            <TableContainer sx={{ overflowX: 'auto' }}>
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>When</TableCell>
                    <TableCell>Who</TableCell>
                    <TableCell>What</TableCell>
                    <TableCell>Details</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {data.items.map((i) => (
                    <TableRow key={i.id} hover>
                      <TableCell sx={{ whiteSpace: 'nowrap' }}>
                        {new Date(i.created_at).toLocaleString()}
                      </TableCell>
                      <TableCell sx={{ whiteSpace: 'nowrap' }}>
                        {i.actor}
                        {i.actor_login && (
                          <Typography
                            variant="caption"
                            color="text.secondary"
                            sx={{ display: 'block' }}
                          >
                            {i.actor_login}
                          </Typography>
                        )}
                      </TableCell>
                      <TableCell sx={{ whiteSpace: 'nowrap' }}>
                        <Chip
                          size="small"
                          variant="outlined"
                          label={ACTION_TEXT[i.action] || i.action}
                        />
                        {i.target_id && (
                          <Typography
                            variant="caption"
                            color="text.secondary"
                            sx={{ display: 'block' }}
                          >
                            {i.target_type} #{i.target_id}
                          </Typography>
                        )}
                      </TableCell>
                      <TableCell>
                        <Typography
                          variant="body2"
                          color="text.secondary"
                          sx={{ overflowWrap: 'anywhere' }}
                        >
                          {details(i.details)}
                        </Typography>
                      </TableCell>
                    </TableRow>
                  ))}
                  {!loading && data.items.length === 0 && (
                    <TableRow>
                      <TableCell colSpan={4}>
                        <Typography color="text.secondary" sx={{ py: 2, textAlign: 'center' }}>
                          Nothing recorded yet.
                        </Typography>
                      </TableCell>
                    </TableRow>
                  )}
                </TableBody>
              </Table>
            </TableContainer>
          )}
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
              {data.total} entr{data.total === 1 ? 'y' : 'ies'}
            </Typography>
            {pages > 1 && <Pagination count={pages} page={page} onChange={(_, p) => setPage(p)} />}
          </Box>
        </CardContent>
      </Card>
    </Box>
  );
}
