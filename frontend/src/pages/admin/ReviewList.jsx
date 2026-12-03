// Admin: every group's proposal with its stage. Opening one shows the AI review panel
// (recommendation, similar ideas in the batch, quota, defense questions). Recording the
// committee decision comes with the Final part.
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link as RouterLink } from 'react-router-dom';
import {
  Alert,
  Box,
  Card,
  CardContent,
  Chip,
  LinearProgress,
  Link,
  MenuItem,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from '@mui/material';
import { listAllProposals } from '../../api/proposals';
import { listGroups } from '../../api/groups';
import { PageHeader } from '../../components/FormFields';

const STAGES = {
  draft: ['Idea draft', 'default'],
  analyzing: ['Analysing', 'info'],
  analyzed: ['Report ready', 'info'],
  scope_confirmed: ['Final Scope confirmed', 'primary'],
  generating: ['Generating', 'info'],
  generated: ['Proposal generated', 'primary'],
  submitted: ['Submitted', 'warning'],
  accepted: ['Accepted', 'success'],
  accepted_with_modifications: ['Accepted with modifications', 'success'],
  major_revision: ['Major revision', 'warning'],
  disapproved: ['Disapproved', 'error'],
};

export default function ReviewList() {
  const [proposals, setProposals] = useState([]);
  const [groups, setGroups] = useState({});
  const [stage, setStage] = useState('');
  const [q, setQ] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [list, g] = await Promise.all([
        listAllProposals({ limit: 200, ...(stage ? { status_filter: stage } : {}) }),
        listGroups({ page_size: 100 }),
      ]);
      setProposals(list);
      setGroups(Object.fromEntries(g.items.map((x) => [x.id, x])));
      setError('');
    } catch {
      setError('The proposals could not be loaded.');
    } finally {
      setLoading(false);
    }
  }, [stage]);

  useEffect(() => {
    load();
  }, [load]);

  const shown = useMemo(() => {
    const term = q.trim().toLowerCase();
    if (!term) return proposals;
    return proposals.filter(
      (p) =>
        p.title.toLowerCase().includes(term) ||
        (groups[p.group_id]?.name || '').toLowerCase().includes(term),
    );
  }, [proposals, groups, q]);

  return (
    <Box sx={{ display: 'grid', gap: 2 }}>
      <PageHeader
        title="Review"
        subtitle="Every group's proposal. Open one for the AI review panel."
      />
      {error && <Alert severity="error">{error}</Alert>}
      <Card>
        <CardContent sx={{ display: 'grid', gap: 2 }}>
          <Box
            sx={{
              display: 'grid',
              gap: 2,
              gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: '240px minmax(0, 1fr)' },
            }}
          >
            <TextField
              select
              size="small"
              label="Stage"
              value={stage}
              onChange={(e) => setStage(e.target.value)}
            >
              <MenuItem value="">All stages</MenuItem>
              {Object.entries(STAGES).map(([key, [label]]) => (
                <MenuItem key={key} value={key}>
                  {label}
                </MenuItem>
              ))}
            </TextField>
            <TextField
              size="small"
              placeholder="Search title or group"
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </Box>
          {loading && <LinearProgress />}
          <TableContainer>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Proposal</TableCell>
                  <TableCell>Group</TableCell>
                  <TableCell>Year</TableCell>
                  <TableCell>Stage</TableCell>
                  <TableCell>Updated</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {shown.map((p) => {
                  const [label, color] = STAGES[p.status] || [p.status, 'default'];
                  const g = groups[p.group_id];
                  return (
                    <TableRow key={p.id} hover>
                      <TableCell>
                        {['draft', 'analyzing'].includes(p.status) ? (
                          p.title
                        ) : (
                          <Link
                            component={RouterLink}
                            to={`/admin/review/${p.id}`}
                            underline="hover"
                          >
                            {p.title}
                          </Link>
                        )}
                      </TableCell>
                      <TableCell>
                        {g ? g.name : `#${p.group_id}`}
                        {g && (
                          <Typography
                            variant="caption"
                            color="text.secondary"
                            sx={{ display: 'block' }}
                          >
                            {g.member_count ?? g.members?.length ?? ''} member(s)
                          </Typography>
                        )}
                      </TableCell>
                      <TableCell>{p.year}</TableCell>
                      <TableCell>
                        <Chip size="small" color={color} variant="outlined" label={label} />
                      </TableCell>
                      <TableCell sx={{ whiteSpace: 'nowrap' }}>
                        {new Date(p.updated_at).toLocaleDateString()}
                      </TableCell>
                    </TableRow>
                  );
                })}
                {!loading && shown.length === 0 && (
                  <TableRow>
                    <TableCell colSpan={5}>
                      <Typography color="text.secondary" sx={{ py: 2, textAlign: 'center' }}>
                        No proposals yet.
                      </Typography>
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          </TableContainer>
        </CardContent>
      </Card>
    </Box>
  );
}
