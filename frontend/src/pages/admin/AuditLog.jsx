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
import { getQuotaStatus, listQuotas } from '../../api/quotas';
import { PageHeader } from '../../components/FormFields';
import { DECISIONS } from '../../components/proposal/decision';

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
  'user.activated': 'Account activated',
  'user.deactivated': 'Account deactivated',
  'user.role_changed': 'Role changed',
  'abstracts.imported': 'Excel imported',
  'abstracts.batch_hidden': 'Batch hidden from AI',
  'abstracts.batch_shown': 'Batch shown to AI',
  'abstracts.batch_deleted': 'Batch deleted',
  'abstracts.deleted': 'Past project deleted',
  'quota.created': 'Quota set',
  'quota.updated': 'Quota changed',
  'settings.updated': 'Setting changed',
};

// Setting keys as the Settings page names them.
const SETTING_TEXT = {
  academic_year: 'Academic year',
  max_group_size: 'Students per group',
  dedupe_threshold: 'Duplicate threshold',
  fyp_milestones: 'FYP milestones',
};

const keyText = (k) => k.replace(/_/g, ' ');

/** One value in plain words: decision codes get their labels, lists and objects become text. */
function valueText(v) {
  if (v === null || v === undefined || v === '') return '';
  if (typeof v === 'string') return DECISIONS[v]?.label ?? v;
  if (Array.isArray(v)) {
    return v
      .map((item) => {
        if (item && typeof item === 'object' && 'name' in item && 'week' in item) {
          return `${item.name} (week ${item.week})`;
        }
        return valueText(item);
      })
      .filter(Boolean)
      .join(', ');
  }
  if (typeof v === 'object') {
    return Object.entries(v)
      .map(([k, x]) => [k, valueText(x)])
      .filter(([, x]) => x)
      .map(([k, x]) => `${keyText(k)}: ${x}`)
      .join(', ');
  }
  return String(v);
}

/** "ProjectRecord" → "Project Record" (the target type is a model name). */
const targetText = (type) => (type || '').replace(/([a-z])([A-Z])/g, '$1 $2');

/** A quota by name: "Graphics Animation (2026)" or "SDG 8 (2026)". */
function quotaName(q, categories) {
  if (!q?.kind) return '';
  const what =
    q.kind === 'sdg'
      ? `SDG ${q.sdg_number}`
      : (categories[q.category_id] ?? `category ${q.category_id}`);
  return q.year ? `${what} (${q.year})` : what;
}

/**
 * The details of one entry as one readable line. `lookup` holds the category names and the
 * quotas by id, because quota entries only store ids (a quota change stores only the limit).
 */
function details(entry, lookup) {
  const d = entry.details;
  if (!d || typeof d !== 'object') return '';
  // Quota set or changed: "Graphics Animation (2026): limit 0"
  if (entry.target_type === 'Quota' && 'max_count' in d) {
    const name = quotaName({ ...lookup.quotas[entry.target_id], ...d }, lookup.categories);
    return name ? `${name}: limit ${d.max_count}` : `limit: ${d.max_count}`;
  }
  const rest = { ...d };
  const parts = [];
  // Setting changed: "FYP milestones: Proposal Defense (week 3), …"
  if ('key' in rest && 'value' in rest) {
    parts.push(`${SETTING_TEXT[rest.key] ?? keyText(rest.key)}: ${valueText(rest.value)}`);
    delete rest.key;
    delete rest.value;
  }
  // Decision corrected: "Major revision → Disapproved"
  if ('from' in rest && 'to' in rest) {
    parts.push(`${valueText(rest.from)} → ${valueText(rest.to)}`);
    delete rest.from;
    delete rest.to;
  }
  // Account changed: only the fields that really changed, "email: old → new"
  if (rest.old && rest.new && typeof rest.old === 'object' && typeof rest.new === 'object') {
    Object.keys(rest.new)
      .filter((k) => rest.old[k] !== rest.new[k])
      .forEach((k) => parts.push(`${keyText(k)}: ${rest.old[k] ?? '–'} → ${rest.new[k] ?? '–'}`));
    delete rest.old;
    delete rest.new;
  }
  // Role changed: "role: student → admin"
  Object.keys(rest)
    .filter((k) => k.startsWith('old_') && `new_${k.slice(4)}` in rest)
    .forEach((k) => {
      const field = k.slice(4);
      parts.push(`${keyText(field)}: ${valueText(rest[k])} → ${valueText(rest[`new_${field}`])}`);
      delete rest[k];
      delete rest[`new_${field}`];
    });
  Object.entries(rest).forEach(([k, v]) => {
    const text = valueText(v);
    if (text) parts.push(`${keyText(k)}: ${text}`);
  });
  return parts.join(' · ');
}

export default function AuditLog() {
  const phone = useMediaQuery((t) => t.breakpoints.down('sm'), { noSsr: true });
  const [action, setAction] = useState('');
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ items: [], total: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [lookup, setLookup] = useState({ categories: {}, quotas: {} });

  // Category names and quotas, so quota entries can show names instead of ids.
  useEffect(() => {
    Promise.all([getQuotaStatus(), listQuotas({ limit: 1000 })])
      .then(([status, quotas]) => {
        setLookup({
          categories: Object.fromEntries(status.categories.map((c) => [c.category_id, c.name])),
          quotas: Object.fromEntries(quotas.map((q) => [q.id, q])),
        });
      })
      .catch(() => {}); // the log still shows, only with ids
  }, []);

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
                        {targetText(i.target_type)} #{i.target_id}
                      </Typography>
                    )}
                  </Box>
                  {details(i, lookup) && (
                    <Typography
                      variant="body2"
                      color="text.secondary"
                      sx={{ overflowWrap: 'anywhere' }}
                    >
                      {details(i, lookup)}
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
                            {targetText(i.target_type)} #{i.target_id}
                          </Typography>
                        )}
                      </TableCell>
                      <TableCell>
                        <Typography
                          variant="body2"
                          color="text.secondary"
                          sx={{ overflowWrap: 'anywhere' }}
                        >
                          {details(i, lookup)}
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
