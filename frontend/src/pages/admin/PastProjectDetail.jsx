// Admin: one past project. The abstract with the AI's reading of it (problem, features,
// category, SDGs), corrections (a changed title/abstract is processed again), run the AI
// again, mark a review note as checked, delete.
import { useCallback, useEffect, useState } from 'react';
import { Link as RouterLink, useNavigate, useParams } from 'react-router-dom';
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
  MenuItem,
  TextField,
  Typography,
} from '@mui/material';
import ArrowBack from '@mui/icons-material/ArrowBack';
import {
  deletePastProject,
  getPastProject,
  reprocessPastProject,
  updatePastProject,
} from '../../api/abstracts';
import { errorCode } from '../../api/client';
import { PageHeader, messageFor } from '../../components/FormFields';
import { statusChip } from './PastProjects';

const MESSAGES = {
  processing_running: 'The AI is already working on this project.',
  validation_error: 'Please check the fields.',
};

function Section({ title, children }) {
  return (
    <Box sx={{ display: 'grid', gap: 0.75 }}>
      <Typography variant="subtitle2" color="text.secondary">
        {title}
      </Typography>
      {children}
    </Box>
  );
}

export default function PastProjectDetail() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const [project, setProject] = useState(null);
  const [edit, setEdit] = useState(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const load = useCallback(async () => {
    try {
      setProject(await getPastProject(projectId));
    } catch {
      setError('This project could not be loaded.');
    }
  }, [projectId]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (!project || !['pending', 'processing'].includes(project.status)) return undefined;
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, [project, load]);

  const act = async (fn, success) => {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const out = await fn();
      if (out && out.id) setProject(out);
      setNotice(success);
      return true;
    } catch (err) {
      setError(messageFor(errorCode(err), MESSAGES));
      return false;
    } finally {
      setBusy(false);
    }
  };

  if (!project) return error ? <Alert severity="error">{error}</Alert> : <CircularProgress />;
  const x = project.extracted || {};

  return (
    <Box sx={{ display: 'grid', gap: 2, maxWidth: 960 }}>
      <Button
        startIcon={<ArrowBack />}
        component={RouterLink}
        to="/admin/projects"
        sx={{ justifySelf: 'start' }}
      >
        Past projects
      </Button>
      <PageHeader
        title={project.title}
        subtitle={`Batch ${project.batch}${project.supervisor ? ` · supervisor ${project.supervisor}` : ''}`}
        actions={
          <>
            {statusChip(project.status)}
            {project.hidden && <Chip size="small" label="Hidden from AI" />}
          </>
        }
      />
      {notice && (
        <Alert severity="success" onClose={() => setNotice('')}>
          {notice}
        </Alert>
      )}
      {error && <Alert severity="error">{error}</Alert>}
      {project.needs_review && (
        <Alert
          severity="warning"
          action={
            <Button
              color="inherit"
              size="small"
              disabled={busy}
              onClick={() =>
                act(
                  () => updatePastProject(project.id, { needs_review: false }),
                  'Marked as checked.',
                )
              }
            >
              Mark as checked
            </Button>
          }
        >
          {project.review_notes || 'This project needs a look.'}
          {project.duplicate_of_id && (
            <>
              {' '}
              <RouterLink to={`/admin/projects/${project.duplicate_of_id}`}>
                Open the earlier project
              </RouterLink>
            </>
          )}
        </Alert>
      )}

      {edit ? (
        <Card>
          <CardContent sx={{ display: 'grid', gap: 2 }}>
            <Typography variant="h6">Correct this project</Typography>
            <TextField
              label="Title"
              value={edit.title}
              onChange={(e) => setEdit({ ...edit, title: e.target.value })}
            />
            <TextField
              label="Abstract"
              multiline
              minRows={8}
              value={edit.abstract}
              onChange={(e) => setEdit({ ...edit, abstract: e.target.value })}
            />
            <Box
              sx={{
                display: 'grid',
                gap: 2,
                gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: '1fr 1fr' },
              }}
            >
              <TextField
                label="Supervisor"
                value={edit.supervisor}
                onChange={(e) => setEdit({ ...edit, supervisor: e.target.value })}
              />
              <TextField
                select
                label="Project type"
                value={edit.project_type}
                onChange={(e) => setEdit({ ...edit, project_type: e.target.value })}
              >
                <MenuItem value="product_service">Product / service</MenuItem>
                <MenuItem value="research">Research</MenuItem>
                <MenuItem value="both">Both</MenuItem>
                <MenuItem value="unclear">Unclear</MenuItem>
              </TextField>
            </Box>
            <Typography variant="body2" color="text.secondary">
              A changed title or abstract is processed by the AI again.
            </Typography>
            <Box sx={{ display: 'flex', gap: 1, justifyContent: 'flex-end' }}>
              <Button onClick={() => setEdit(null)}>Cancel</Button>
              <Button
                variant="contained"
                disabled={busy || !edit.title.trim() || edit.abstract.trim().length < 10}
                onClick={async () => {
                  const body = {};
                  ['title', 'abstract', 'supervisor', 'project_type'].forEach((k) => {
                    const v = (edit[k] || '').trim();
                    if (v !== (project[k] || '')) body[k] = v || null;
                  });
                  if (await act(() => updatePastProject(project.id, body), 'Saved.')) setEdit(null);
                }}
              >
                Save
              </Button>
            </Box>
          </CardContent>
        </Card>
      ) : (
        <Card>
          <CardContent sx={{ display: 'grid', gap: 2.5 }}>
            <Section title="Abstract">
              <Typography sx={{ whiteSpace: 'pre-wrap' }}>{project.abstract}</Typography>
            </Section>
            {project.status === 'completed' ? (
              <>
                {x.problem && (
                  <Section title="Problem (AI)">
                    <Typography>{x.problem}</Typography>
                  </Section>
                )}
                {x.features?.length > 0 && (
                  <Section title="Features found by the AI">
                    <Box sx={{ display: 'flex', gap: 0.75, flexWrap: 'wrap' }}>
                      {x.features.map((f) => (
                        <Chip
                          key={f.name}
                          size="small"
                          label={f.name}
                          variant={f.is_generic ? 'outlined' : 'filled'}
                          title={f.evidence || ''}
                        />
                      ))}
                    </Box>
                    <Typography variant="caption" color="text.secondary">
                      Outlined = generic feature (login, dashboard…), not used for similarity.
                    </Typography>
                  </Section>
                )}
                <Box
                  sx={{
                    display: 'grid',
                    gap: 2,
                    gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: '1fr 1fr' },
                  }}
                >
                  {x.primary_category && (
                    <Section title="Category (AI)">
                      <Typography>
                        {x.primary_category}
                        {x.secondary_category ? ` · also ${x.secondary_category}` : ''}
                      </Typography>
                    </Section>
                  )}
                  {x.sdgs?.length > 0 && (
                    <Section title="SDGs (AI)">
                      <Box sx={{ display: 'flex', gap: 0.75, flexWrap: 'wrap' }}>
                        {x.sdgs.map((n) => (
                          <Chip
                            key={n}
                            size="small"
                            color="primary"
                            variant="outlined"
                            label={`SDG ${n}`}
                          />
                        ))}
                      </Box>
                    </Section>
                  )}
                </Box>
              </>
            ) : (
              <Alert severity="info">
                {['pending', 'processing'].includes(project.status)
                  ? 'The AI is reading this abstract. This page updates by itself.'
                  : 'The AI could not process this abstract. Correct it or run the AI again.'}
              </Alert>
            )}
            <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
              <Button
                variant="outlined"
                onClick={() =>
                  setEdit({
                    title: project.title,
                    abstract: project.abstract,
                    supervisor: project.supervisor || '',
                    project_type: project.project_type || 'unclear',
                  })
                }
              >
                Correct
              </Button>
              <Button
                disabled={busy || ['pending', 'processing'].includes(project.status)}
                onClick={() =>
                  act(
                    () => reprocessPastProject(project.id),
                    'The AI will process this project again.',
                  )
                }
              >
                Run AI again
              </Button>
              <Button color="error" onClick={() => setConfirmDelete(true)}>
                Delete
              </Button>
            </Box>
          </CardContent>
        </Card>
      )}

      <Dialog open={confirmDelete} onClose={() => setConfirmDelete(false)}>
        <DialogTitle>Delete this project?</DialogTitle>
        <DialogContent>
          <Typography>“{project.title}” and its AI data are deleted for good.</Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setConfirmDelete(false)}>Cancel</Button>
          <Button
            color="error"
            variant="contained"
            onClick={async () => {
              setConfirmDelete(false);
              try {
                await deletePastProject(project.id);
                navigate('/admin/projects');
              } catch (err) {
                setError(messageFor(errorCode(err), MESSAGES));
              }
            }}
          >
            Delete
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
