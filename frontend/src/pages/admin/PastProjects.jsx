// Admin: the knowledge base. One card per batch (processed / processing / review /
// hidden, with hide-show and delete), then the projects table with filters and search.
import { useCallback, useEffect, useState } from 'react';
import { Link as RouterLink } from 'react-router-dom';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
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
import UploadFileOutlined from '@mui/icons-material/UploadFileOutlined';
import { deleteBatch, listBatches, listPastProjects, setBatchHidden } from '../../api/abstracts';
import { errorCode } from '../../api/client';
import { PageHeader, messageFor, HIDE_ON_PHONE } from '../../components/FormFields';

const STATUS = {
  completed: { label: 'Processed', color: 'success' },
  pending: { label: 'Waiting for AI', color: 'default' },
  processing: { label: 'AI working', color: 'info' },
  review_required: { label: 'AI failed', color: 'error' },
  failed: { label: 'Failed', color: 'error' },
};

export function statusChip(status) {
  const s = STATUS[status] || { label: status, color: 'default' };
  return <Chip size="small" variant="outlined" color={s.color} label={s.label} />;
}

function BatchCard({ b, onHide, onDelete }) {
  const done = b.total ? Math.round((b.completed / b.total) * 100) : 0;
  const allHidden = b.hidden === b.total;
  return (
    <Card variant={allHidden ? 'outlined' : 'elevation'} sx={{ opacity: allHidden ? 0.7 : 1 }}>
      <CardContent sx={{ display: 'grid', gap: 1.25 }}>
        <Box
          sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 1 }}
        >
          <Typography variant="h6">{b.batch}</Typography>
          {allHidden ? (
            <Chip size="small" label="Hidden from AI" />
          ) : (
            <Chip size="small" color="primary" variant="outlined" label={`${b.total} projects`} />
          )}
        </Box>
        <Box>
          <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
            <Typography variant="caption" color="text.secondary">
              AI processed
            </Typography>
            <Typography variant="caption">
              {b.completed} / {b.total}
            </Typography>
          </Box>
          <LinearProgress variant="determinate" value={done} sx={{ height: 6, borderRadius: 3 }} />
        </Box>
        <Box sx={{ display: 'flex', gap: 0.75, flexWrap: 'wrap' }}>
          {b.in_progress > 0 && (
            <Chip size="small" color="info" label={`${b.in_progress} in progress`} />
          )}
          {b.failed > 0 && <Chip size="small" color="error" label={`${b.failed} failed`} />}
          {b.needs_review > 0 && (
            <Chip size="small" color="warning" label={`${b.needs_review} to review`} />
          )}
        </Box>
        <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
          <Button size="small" onClick={() => onHide(b, !allHidden)}>
            {allHidden ? 'Show to AI again' : 'Hide from AI'}
          </Button>
          <Button size="small" color="error" onClick={() => onDelete(b)}>
            Delete batch
          </Button>
        </Box>
      </CardContent>
    </Card>
  );
}

export default function PastProjects() {
  const [batches, setBatches] = useState([]);
  const [projects, setProjects] = useState([]);
  const [filter, setFilter] = useState({ batch: '', show: 'all', q: '' });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [toDelete, setToDelete] = useState(null);
  const [typed, setTyped] = useState('');

  const loadBatches = useCallback(async () => {
    try {
      setBatches(await listBatches());
    } catch (err) {
      setError(messageFor(errorCode(err), {}, 'The batches could not be loaded.'));
    }
  }, []);

  const loadProjects = useCallback(async () => {
    setLoading(true);
    try {
      const params = { limit: 500 };
      if (filter.batch) params.batch = filter.batch;
      if (filter.q.trim()) params.q = filter.q.trim();
      if (filter.show === 'review') params.needs_review = true;
      if (filter.show === 'failed') params.status_filter = 'review_required';
      setProjects(await listPastProjects(params));
    } catch (err) {
      setError(messageFor(errorCode(err), {}, 'The projects could not be loaded.'));
    } finally {
      setLoading(false);
    }
  }, [filter]);

  useEffect(() => {
    loadBatches();
  }, [loadBatches]);

  useEffect(() => {
    const t = setTimeout(loadProjects, 250);
    return () => clearTimeout(t);
  }, [loadProjects]);

  // while the AI is still working on a batch, refresh the counts every 10 seconds
  useEffect(() => {
    if (!batches.some((b) => b.in_progress > 0)) return undefined;
    const t = setInterval(() => {
      loadBatches();
      loadProjects();
    }, 10000);
    return () => clearInterval(t);
  }, [batches, loadBatches, loadProjects]);

  const hide = async (b, hidden) => {
    setError('');
    try {
      await setBatchHidden(b.batch, hidden);
      setNotice(
        hidden
          ? `${b.batch} is hidden: new ideas are no longer compared with it.`
          : `${b.batch} is used in the comparison again.`,
      );
      loadBatches();
      loadProjects();
    } catch (err) {
      setError(messageFor(errorCode(err), {}));
    }
  };

  const remove = async () => {
    const b = toDelete;
    setToDelete(null);
    setTyped('');
    try {
      const res = await deleteBatch(b.batch);
      setNotice(`${b.batch} deleted (${res.deleted} projects).`);
      if (filter.batch === b.batch) setFilter({ ...filter, batch: '' });
      loadBatches();
      loadProjects();
    } catch (err) {
      setError(messageFor(errorCode(err), {}));
    }
  };

  return (
    <Box sx={{ display: 'grid', gap: 2 }}>
      <PageHeader
        title="Past projects"
        subtitle="The knowledge base every new idea is compared with."
        actions={
          <Button
            variant="contained"
            startIcon={<UploadFileOutlined />}
            component={RouterLink}
            to="/admin/import"
          >
            Upload a batch
          </Button>
        }
      />
      {notice && (
        <Alert severity="success" onClose={() => setNotice('')}>
          {notice}
        </Alert>
      )}
      {error && (
        <Alert severity="error" onClose={() => setError('')}>
          {error}
        </Alert>
      )}

      {batches.length === 0 && !loading && (
        <Alert severity="info">No past projects yet. Upload the abstracts Excel of a batch.</Alert>
      )}
      <Box
        sx={{
          display: 'grid',
          gap: 2,
          gridTemplateColumns: {
            xs: 'minmax(0, 1fr)',
            sm: 'repeat(2, minmax(0, 1fr))',
            lg: 'repeat(3, minmax(0, 1fr))',
          },
        }}
      >
        {batches.map((b) => (
          <BatchCard key={b.batch} b={b} onHide={hide} onDelete={setToDelete} />
        ))}
      </Box>

      <Card>
        <CardContent sx={{ display: 'grid', gap: 2 }}>
          <Box
            sx={{
              display: 'grid',
              gap: 2,
              gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: '160px 200px minmax(0, 1fr)' },
            }}
          >
            <TextField
              select
              size="small"
              label="Batch"
              value={filter.batch}
              onChange={(e) => setFilter({ ...filter, batch: e.target.value })}
            >
              <MenuItem value="">All batches</MenuItem>
              {batches.map((b) => (
                <MenuItem key={b.batch} value={b.batch}>
                  {b.batch}
                </MenuItem>
              ))}
            </TextField>
            <TextField
              select
              size="small"
              label="Show"
              value={filter.show}
              onChange={(e) => setFilter({ ...filter, show: e.target.value })}
            >
              <MenuItem value="all">All projects</MenuItem>
              <MenuItem value="review">To review</MenuItem>
              <MenuItem value="failed">AI failed</MenuItem>
            </TextField>
            <TextField
              size="small"
              placeholder="Search title or abstract"
              value={filter.q}
              onChange={(e) => setFilter({ ...filter, q: e.target.value })}
            />
          </Box>
          {loading && <LinearProgress />}
          <TableContainer>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Title</TableCell>
                  <TableCell>Batch</TableCell>
                  <TableCell sx={HIDE_ON_PHONE}>Type</TableCell>
                  <TableCell>AI</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {projects.map((p) => (
                  <TableRow key={p.id} hover sx={{ opacity: p.hidden ? 0.6 : 1 }}>
                    <TableCell>
                      <Link component={RouterLink} to={`/admin/projects/${p.id}`} underline="hover">
                        {p.title}
                      </Link>
                      {p.needs_review && (
                        <Typography
                          variant="caption"
                          color="warning.main"
                          sx={{ display: 'block' }}
                        >
                          {p.review_notes || 'Needs review'}
                        </Typography>
                      )}
                    </TableCell>
                    <TableCell>{p.batch}</TableCell>
                    <TableCell sx={{ ...HIDE_ON_PHONE, whiteSpace: 'nowrap' }}>
                      {(p.project_type || '').replace('_', ' / ')}
                    </TableCell>
                    <TableCell>{statusChip(p.status)}</TableCell>
                  </TableRow>
                ))}
                {!loading && projects.length === 0 && (
                  <TableRow>
                    <TableCell colSpan={4}>
                      <Typography color="text.secondary" sx={{ py: 2, textAlign: 'center' }}>
                        No projects match.
                      </Typography>
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          </TableContainer>
          <Typography variant="body2" color="text.secondary">
            {projects.length} project(s)
          </Typography>
        </CardContent>
      </Card>

      <Dialog open={Boolean(toDelete)} onClose={() => setToDelete(null)}>
        <DialogTitle>Delete batch {toDelete?.batch}?</DialogTitle>
        <DialogContent sx={{ display: 'grid', gap: 2 }}>
          <Typography>
            All {toDelete?.total} projects of {toDelete?.batch} and their AI data are deleted for
            good. Old student reports keep their scores but lose the link to these projects.
          </Typography>
          <Typography variant="body2" color="text.secondary">
            To only stop comparing with this batch, use “Hide from AI” instead. Type the batch to
            confirm:
          </Typography>
          <TextField
            size="small"
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            placeholder={toDelete?.batch}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setToDelete(null)}>Cancel</Button>
          <Button
            color="error"
            variant="contained"
            disabled={typed !== toDelete?.batch}
            onClick={remove}
          >
            Delete
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
