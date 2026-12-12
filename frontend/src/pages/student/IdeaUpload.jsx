// Student: my idea. A short form (title, idea, problem, users, features, tools, the
// group's own category/SDG choice) and an optional idea file (PDF/DOCX/TXT) whose text
// becomes the idea. Analyze queues the AI analysis; the page waits and opens the report.
import { useEffect, useRef, useState } from 'react';
import { Link as RouterLink, useNavigate } from 'react-router-dom';
import {
  Alert,
  Autocomplete,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  FormControlLabel,
  LinearProgress,
  MenuItem,
  Radio,
  RadioGroup,
  TextField,
  Typography,
} from '@mui/material';
import UploadFileOutlined from '@mui/icons-material/UploadFileOutlined';
import AutoAwesomeOutlined from '@mui/icons-material/AutoAwesomeOutlined';
import useMyProposal from '../../hooks/useMyProposal';
import {
  analyzeProposal,
  createProposal,
  getProposal,
  updateProposal,
  uploadIdeaFile,
} from '../../api/proposals';
import { getQuotaStatus } from '../../api/quotas';
import { errorCode } from '../../api/client';
import { PageHeader, messageFor, toLines } from '../../components/FormFields';

const EDITABLE = ['draft', 'analyzed', 'major_revision'];
const MAX_MB = 10;
// form fields filled from the idea file's headings, as the student sees them
const FIELD_NAMES = {
  title: 'project title',
  project_type: 'project type',
  idea: 'your idea',
  problem: 'problem it solves',
  users: 'target users',
  features: 'main features',
  tools: 'tools and technology',
  supervisors: 'supervisor',
};

const MESSAGES = {
  proposal_exists: 'Your group already has a proposal. Reload the page.',
  no_group: 'Create or join a group first.',
  proposal_locked: 'The idea cannot be changed at this stage.',
  analysis_running: 'The analysis is already running.',
  idea_missing: 'Write your idea or upload a file first.',
  unsupported_file_type: 'Use a PDF, DOCX or TXT file.',
  file_too_large: `The file is larger than ${MAX_MB} MB.`,
  empty_file: 'The file is empty.',
  no_text_found: 'No text was found in the file (a scanned PDF?). Upload a file with real text.',
  text_extraction_failed: 'The text could not be read from this file.',
  validation_error: 'Please check the fields.',
};

const emptyForm = {
  title: '',
  project_type: 'product_service',
  idea_text: '',
  problem: '',
  users: '',
  features: '',
  tools: '',
  category: '',
  sdgs: [],
  supervisor: '',
};

function fromProposal(p) {
  const f = p.form_data || {};
  const list = (v) => (Array.isArray(v) ? v.join('\n') : v || '');
  return {
    title: p.title || '',
    project_type: p.project_type || 'product_service',
    idea_text: p.idea_text || '',
    problem: f.problem || '',
    users: f.users || '',
    features: list(f.features),
    tools: list(f.tools),
    category: f.category || '',
    sdgs: (f.sdgs || []).map(Number),
    supervisor: list(f.supervisors),
  };
}

function toBody(form) {
  const form_data = {
    title: form.title.trim(),
    problem: form.problem.trim(),
    users: form.users.trim(),
    features: toLines(form.features),
    tools: toLines(form.tools),
    category: form.category,
    sdgs: form.sdgs,
    supervisors: toLines(form.supervisor),
  };
  Object.keys(form_data).forEach((k) => {
    const v = form_data[k];
    if (v === '' || (Array.isArray(v) && v.length === 0)) delete form_data[k];
  });
  return {
    title: form.title.trim(),
    project_type: form.project_type,
    idea_text: form.idea_text.trim() || null,
    form_data,
  };
}

export default function IdeaUpload() {
  const navigate = useNavigate();
  const { proposal: loaded, state, reload } = useMyProposal();
  const [proposal, setProposal] = useState(null);
  const [form, setForm] = useState(emptyForm);
  const [lists, setLists] = useState({ categories: [], sdgs: [] });
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [dirty, setDirty] = useState(false);
  const fileInput = useRef(null);

  useEffect(() => {
    getQuotaStatus()
      .then((q) => setLists({ categories: q.categories, sdgs: q.sdgs }))
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (loaded) {
      setProposal(loaded);
      setForm(fromProposal(loaded));
    }
  }, [loaded]);

  // while the analysis runs, check every 4 seconds and open the report when it is ready
  useEffect(() => {
    if (proposal?.status !== 'analyzing') return undefined;
    const timer = setInterval(async () => {
      try {
        const fresh = await getProposal(proposal.id);
        setProposal(fresh);
        if (fresh.status === 'analyzed') navigate('/report');
        else if (fresh.status === 'draft')
          setError('The analysis could not finish. Please try again.');
      } catch {
        /* keep waiting */
      }
    }, 4000);
    return () => clearInterval(timer);
  }, [proposal?.status, proposal?.id, navigate]);

  if (state === 'loading') return <CircularProgress />;
  if (state === 'error') return <Alert severity="error">Your idea could not be loaded.</Alert>;
  if (state === 'no_group') {
    return (
      <Alert
        severity="info"
        action={
          <Button component={RouterLink} to="/group">
            Open
          </Button>
        }
      >
        Create or join a group first.
      </Alert>
    );
  }

  const status = proposal?.status;
  const editable = !proposal || EDITABLE.includes(status);
  const set = (key) => (e) => {
    setForm({ ...form, [key]: e.target.value });
    setDirty(true);
  };

  const save = async () => {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const body = toBody(form);
      const saved = proposal ? await updateProposal(proposal.id, body) : await createProposal(body);
      setProposal(saved);
      setDirty(false);
      if (!proposal) reload();
      setNotice(
        status === 'analyzed' && saved.status === 'draft'
          ? 'Saved. The idea changed, so analyse it again for a new report.'
          : 'Saved.',
      );
      return saved;
    } catch (err) {
      setError(messageFor(errorCode(err), MESSAGES));
      return null;
    } finally {
      setBusy(false);
    }
  };

  const upload = async (file) => {
    if (!file) return;
    setError('');
    setNotice('');
    if (file.size > MAX_MB * 1024 * 1024) {
      setError(MESSAGES.file_too_large);
      return;
    }
    let current = proposal;
    if (!current || dirty) current = await save();
    if (!current) return;
    setBusy(true);
    try {
      const res = await uploadIdeaFile(current.id, file);
      const fresh = await getProposal(current.id);
      setProposal(fresh);
      setForm(fromProposal(fresh));
      const filled = (res.filled_fields || []).map((f) => FIELD_NAMES[f] || f);
      setNotice(
        filled.length
          ? `"${file.name}" uploaded: ${res.extracted_words} words read. Filled from its headings: ${filled.join(', ')}. Check them and change anything that is not right.`
          : `"${file.name}" uploaded: ${res.extracted_words} words read. They are now your idea text below (no headings found to fill the other boxes).`,
      );
    } catch (err) {
      setError(messageFor(errorCode(err), MESSAGES));
    } finally {
      setBusy(false);
      if (fileInput.current) fileInput.current.value = '';
    }
  };

  const analyze = async () => {
    let current = proposal;
    if (!current || dirty) current = await save();
    if (!current) return;
    setBusy(true);
    setError('');
    try {
      setProposal(await analyzeProposal(current.id));
    } catch (err) {
      setError(messageFor(errorCode(err), MESSAGES));
    } finally {
      setBusy(false);
    }
  };

  const canAnalyze = form.title.trim() && (form.idea_text.trim() || form.problem.trim());
  const sdgOptions = lists.sdgs.map((s) => s.sdg_number);
  const sdgName = (n) => lists.sdgs.find((s) => s.sdg_number === n)?.name || '';

  return (
    <Box sx={{ display: 'grid', gap: 2, maxWidth: 880 }}>
      <PageHeader
        title="My idea"
        subtitle="Describe your FYP idea in your own words (English or Roman Urdu). The AI compares it with past projects."
      />
      {notice && (
        <Alert severity="success" onClose={() => setNotice('')}>
          {notice}
        </Alert>
      )}
      {error && <Alert severity="error">{error}</Alert>}

      {status === 'analyzing' && (
        <Card>
          <CardContent sx={{ display: 'grid', gap: 1.5 }}>
            <Typography variant="h6">Analysing your idea…</Typography>
            <Typography variant="body2" color="text.secondary">
              The AI is searching past projects, comparing features and preparing suggestions. This
              usually takes 1–3 minutes. The report opens by itself.
            </Typography>
            <LinearProgress />
          </CardContent>
        </Card>
      )}
      {!editable && status !== 'analyzing' && (
        <Alert
          severity="info"
          action={
            <Button component={RouterLink} to="/">
              Home
            </Button>
          }
        >
          Your idea is locked at this stage ({status.replace(/_/g, ' ')}).
        </Alert>
      )}
      {status === 'analyzed' && (
        <Alert
          severity="success"
          action={
            <Button component={RouterLink} to="/report">
              Open report
            </Button>
          }
        >
          Your Readiness Report is ready. Changing the idea now means analysing it again.
        </Alert>
      )}

      <Card>
        <CardContent sx={{ display: 'grid', gap: 2.5 }}>
          <TextField
            label="Project title"
            required
            value={form.title}
            onChange={set('title')}
            disabled={!editable}
            slotProps={{ htmlInput: { maxLength: 200 } }}
          />
          <Box>
            <Typography variant="body2" color="text.secondary">
              Project type
            </Typography>
            <RadioGroup row value={form.project_type} onChange={set('project_type')}>
              <FormControlLabel
                value="product_service"
                control={<Radio />}
                label="Product / service"
                disabled={!editable}
              />
              <FormControlLabel
                value="research"
                control={<Radio />}
                label="Research"
                disabled={!editable}
              />
            </RadioGroup>
          </Box>

          <Box sx={{ display: 'grid', gap: 1 }}>
            <TextField
              label="Your idea"
              multiline
              minRows={6}
              value={form.idea_text}
              onChange={set('idea_text')}
              disabled={!editable}
              placeholder="What will you build, for whom, and how? A few paragraphs are enough."
              helperText="Or upload your idea document. Parts under headings like Problem, Target users, Main features and Tools and technology go into their own boxes below."
            />
            <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
              <input
                ref={fileInput}
                type="file"
                hidden
                accept=".pdf,.docx,.txt"
                onChange={(e) => upload(e.target.files?.[0])}
              />
              <Button
                variant="outlined"
                startIcon={<UploadFileOutlined />}
                onClick={() => fileInput.current?.click()}
                disabled={!editable || busy || !form.title.trim()}
              >
                Upload idea file
              </Button>
              <Typography variant="caption" color="text.secondary">
                PDF, DOCX or TXT, up to {MAX_MB} MB
                {!form.title.trim() && ' · write the title first'}
              </Typography>
            </Box>
          </Box>

          <TextField
            label="Problem it solves"
            multiline
            minRows={2}
            value={form.problem}
            onChange={set('problem')}
            disabled={!editable}
          />
          <TextField
            label="Target users"
            value={form.users}
            onChange={set('users')}
            disabled={!editable}
            placeholder="e.g. dentists in small clinics"
          />
          <TextField
            label="Main features (one per line)"
            multiline
            minRows={3}
            value={form.features}
            onChange={set('features')}
            disabled={!editable}
          />
          <TextField
            label="Tools and technology (one per line)"
            multiline
            minRows={2}
            value={form.tools}
            onChange={set('tools')}
            disabled={!editable}
          />
          <Box
            sx={{
              display: 'grid',
              gap: 2,
              gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: '1fr 1fr' },
            }}
          >
            <TextField
              select
              label="Your category (optional)"
              value={form.category}
              onChange={set('category')}
              disabled={!editable}
              helperText="The AI also suggests one."
            >
              <MenuItem value="">Not sure</MenuItem>
              {lists.categories.map((c) => (
                <MenuItem key={c.category_id} value={c.name}>
                  {c.name}
                </MenuItem>
              ))}
            </TextField>
            <Autocomplete
              multiple
              options={sdgOptions}
              value={form.sdgs}
              onChange={(_, v) => {
                setForm({ ...form, sdgs: v });
                setDirty(true);
              }}
              disabled={!editable}
              getOptionLabel={(n) => `SDG ${n}: ${sdgName(n)}`}
              renderValue={(value, getItemProps) =>
                value.map((n, i) => (
                  <Chip size="small" label={`SDG ${n}`} {...getItemProps({ index: i })} key={n} />
                ))
              }
              renderInput={(params) => (
                <TextField
                  {...params}
                  label="Your SDGs (optional)"
                  helperText="The AI also suggests SDGs."
                />
              )}
            />
          </Box>
          <TextField
            label="Supervisor (optional, one per line)"
            value={form.supervisor}
            onChange={set('supervisor')}
            disabled={!editable}
          />

          {editable && status !== 'analyzing' && (
            <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', justifyContent: 'flex-end' }}>
              <Button
                onClick={save}
                disabled={busy || !form.title.trim() || (!dirty && Boolean(proposal))}
              >
                {proposal ? 'Save changes' : 'Save draft'}
              </Button>
              <Button
                variant="contained"
                startIcon={<AutoAwesomeOutlined />}
                onClick={analyze}
                disabled={busy || !canAnalyze}
              >
                {status === 'analyzed' ? 'Analyse again' : 'Analyze my idea'}
              </Button>
            </Box>
          )}
        </CardContent>
      </Card>
    </Box>
  );
}
