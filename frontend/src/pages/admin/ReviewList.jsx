// Admin: the review queue. Submitted proposals first (oldest submission first), with
// what is needed to pick one: score, band, category, SDGs and the AI recommendation.
import { useCallback, useEffect, useState } from 'react';
import { Link as RouterLink } from 'react-router-dom';
import {
  Alert,
  Box,
  Card,
  CardContent,
  Chip,
  LinearProgress,
  Link,
  Tab,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Tabs,
  Typography,
} from '@mui/material';
import { getReviewQueue } from '../../api/review';
import { HIDE_ON_PHONE, PageHeader, PHONE_ONLY } from '../../components/FormFields';
import { DECISIONS, RECOMMENDATIONS, when } from '../../components/proposal/decision';

const BAND = { safe: 'success', warning: 'warning', high_risk: 'error' };
const TABS = [
  ['submitted', 'Waiting for decision'],
  ['', 'All reviewed'],
];

export default function ReviewList() {
  const [tab, setTab] = useState('submitted');
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setRows(await getReviewQueue(tab ? { status_filter: tab } : {}));
      setError('');
    } catch {
      setError('The review queue could not be loaded.');
    } finally {
      setLoading(false);
    }
  }, [tab]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <Box sx={{ display: 'grid', gap: 2 }}>
      <PageHeader
        title="Review"
        subtitle="Submitted proposals. Open one to see the proposal, the AI review and to record the committee decision."
      />
      {error && <Alert severity="error">{error}</Alert>}
      <Card>
        <CardContent sx={{ display: 'grid', gap: 1 }}>
          <Tabs value={tab} onChange={(_, v) => setTab(v)}>
            {TABS.map(([value, label]) => (
              <Tab key={value || 'all'} value={value} label={label} />
            ))}
          </Tabs>
          {loading && <LinearProgress />}
          <TableContainer sx={{ overflowX: 'auto' }}>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Proposal</TableCell>
                  <TableCell sx={HIDE_ON_PHONE}>Group</TableCell>
                  <TableCell>Similarity</TableCell>
                  <TableCell sx={HIDE_ON_PHONE}>Category / SDGs</TableCell>
                  <TableCell sx={HIDE_ON_PHONE}>AI recommends</TableCell>
                  <TableCell>{tab ? 'Submitted' : 'Decision'}</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {rows.map((r) => {
                  const d = DECISIONS[r.status];
                  return (
                    <TableRow key={r.proposal_id} hover>
                      <TableCell>
                        <Link
                          component={RouterLink}
                          to={`/admin/review/${r.proposal_id}`}
                          underline="hover"
                        >
                          {r.title}
                        </Link>
                        {r.submitted_version && (
                          <Typography
                            variant="caption"
                            color="text.secondary"
                            sx={{ display: 'block' }}
                          >
                            version {r.submitted_version}
                          </Typography>
                        )}
                        <Typography variant="caption" color="text.secondary" sx={PHONE_ONLY}>
                          {r.group_name}
                        </Typography>
                      </TableCell>
                      <TableCell sx={HIDE_ON_PHONE}>{r.group_name}</TableCell>
                      <TableCell sx={{ whiteSpace: 'nowrap' }}>
                        {r.band ? (
                          <Chip
                            size="small"
                            variant="outlined"
                            color={BAND[r.band] || 'default'}
                            label={`${Math.round(r.score)} · ${r.band.replace('_', ' ')}`}
                          />
                        ) : (
                          '—'
                        )}
                      </TableCell>
                      <TableCell sx={HIDE_ON_PHONE}>
                        {r.primary_category || '—'}
                        {r.sdgs?.length > 0 && (
                          <Typography
                            variant="caption"
                            color="text.secondary"
                            sx={{ display: 'block' }}
                          >
                            SDG {r.sdgs.join(', ')}
                          </Typography>
                        )}
                      </TableCell>
                      <TableCell sx={HIDE_ON_PHONE}>
                        {RECOMMENDATIONS[r.recommendation] || '—'}
                      </TableCell>
                      <TableCell sx={{ whiteSpace: { xs: 'normal', sm: 'nowrap' } }}>
                        {r.status === 'submitted' ? (
                          when(r.submitted_at)
                        ) : (
                          <Chip
                            size="small"
                            color={d?.color || 'default'}
                            label={d?.label || r.status}
                          />
                        )}
                      </TableCell>
                    </TableRow>
                  );
                })}
                {!loading && rows.length === 0 && (
                  <TableRow>
                    <TableCell colSpan={6}>
                      <Typography color="text.secondary" sx={{ py: 2, textAlign: 'center' }}>
                        {tab
                          ? 'No proposal is waiting for a decision.'
                          : 'No reviewed proposals yet.'}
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
