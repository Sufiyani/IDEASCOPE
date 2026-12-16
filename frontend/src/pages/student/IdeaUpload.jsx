// Student: my idea. Two separate ways to give it, one at a time:
//  - fill in the form (idea, problem, users, features, tools, own category/SDG choice), or
//  - upload a report or proposal (PDF/DOCX/TXT): the AI reads all of it; no box is filled.
// The chosen tab is the only input the analysis reads; the other one is kept, not used.
// Analyze queues the AI analysis; the page waits and opens the report.
// After the committee disapproves an idea, 'Start a new idea' opens an empty page: the
// next save creates a new proposal and the old one stays in the records.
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
  Tab,
  Tabs,
  TextField,
  Typography,
} from '@mui/material';
import UploadFileOutlined from '@mui/icons-material/UploadFileOutlined';
import DescriptionOutlined from '@mui/icons-material/DescriptionOutlined';
import EditNoteOutlined from '@mui/icons-material/EditNoteOutlined';
import AutoAwesomeOutlined from '@mui/icons-material/AutoAwesomeOutlined';
import RestartAltOutlined from '@mui/icons-material/RestartAltOutlined';
import useMyProposal from '../../hooks/useMyProposal';
import {
  analyzeProposal,
  createProposal,
  getDecision,
  getProposal,
  listIdeaFiles,
  updateProposal,
  uploadIdeaFile,
} from '../../api/proposals';
import { getQuotaStatus } from '../../api/quotas';
import { errorCode } from '../../api/client';
import { PageHeader, messageFor, toLines, TWO_COLUMNS } from '../../components/FormFields';

const EDITABLE = ['draft', 'analyzed', 'major_revision'];
const MAX_MB = 10;
const MESSAGES = {
  proposal_exists: 'Your group already has a proposal. Reload the page.',
  no_group: 'Create or join a group first.',
  proposal_locked: 'The idea cannot be changed at this stage.',
  analysis_running: 'The analysis is already running.',
  idea_missing: 'Write your idea in the form first.',
  report_missing: 'Upload your report first.',
  report_too_long:
    'The file is too long (more than about 120 pages of text). Upload only the proposal part.',
  unsupported_file_type: 'Use a PDF, DOCX or TXT file.',
  file_too_large: `The file is larger than ${MAX_MB} MB.`,
  empty_file: 'The file is empty.',
  no_text_found:
    'No text could be read from this file. A scanned PDF has only pictures of the pages: upload the Word file or a PDF with real text.',
  text_extraction_failed: 'The text could not be read from this file.',
  validation_error: 'Please check the fields.',
  title_missing: 'Write the project title first.',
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
  // 'form' or 'upload': the only input the analysis reads
  const [mode, setMode] = useState('form');
  const [reportName, setReportName] = useState('');
  const [titleError, setTitleError] = useState(false);
  // the disapproved idea the group is moving on from, and the committee's remark on it
  const [previous, setPrevious] = useState(null);
  const [remark, setRemark] = useState('');
  const fileInput = useRef(null);
  const titleInput = useRef(null);

  useEffect(() => {
    getQuotaStatus()
      .then((q) => setLists({ categories: q.categories, sdgs: q.sdgs }))
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (loaded) {
      setProposal(loaded);
      setForm(fromProposal(loaded));
      setMode(loaded.input_mode || 'form');
      setPrevious(null);
      setRemark('');
      if (loaded.status === 'disapproved') {
        getDecision(loaded.id)
          .then((d) => setRemark(d.comments || ''))
          .catch(() => {});
      }
      if (loaded.idea_document_id) {
        listIdeaFiles(loaded.id)
          .then((files) => setReportName(files[0]?.file_name || ''))
          .catch(() => {});
      }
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
    if (key === 'title') setTitleError(false);
  };

  // leave the disapproved idea: an empty page; the next save creates a new proposal
  const startNewIdea = () => {
    setPrevious(proposal);
    setProposal(null);
    setForm(emptyForm);
    setMode('form');
    setReportName('');
    setDirty(false);
    setError('');
    setNotice('');
    setTitleError(false);
  };

  const needTitle = () => {
    if (form.title.trim()) return false;
    setTitleError(true);
    setError(MESSAGES.title_missing);
    titleInput.current?.focus();
    return true;
  };

  // only one input is analysed: switching tabs tells the server which one
  const switchMode = async (next) => {
    if (next === mode) return;
    const before = mode;
    setMode(next);
    setError('');
    setNotice('');
    if (!proposal || !editable) return;
    try {
      const saved = await updateProposal(proposal.id, { input_mode: next });
      setProposal(saved);
      const again =
        status === 'analyzed' && saved.status === 'draft' ? ' Analyse again for a new report.' : '';
      setNotice(
        next === 'upload'
          ? `The analysis will now read your uploaded report, not the form. Your form answers are kept.${again}`
          : `The analysis will now read the form, not the uploaded report. Your report is kept.${again}`,
      );
    } catch (err) {
      setMode(before);
      setError(messageFor(errorCode(err), MESSAGES));
    }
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

  const pickFile = () => {
    setError('');
    if (needTitle()) return;
    fileInput.current?.click();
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
      setProposal(await getProposal(current.id));
      setMode('upload');
      setReportName(res.document.file_name);
      setNotice(
        `"${file.name}" uploaded: ${res.extracted_words} words read. Press Analyze: the AI reads the whole report.`,
      );
    } catch (err) {
      setError(messageFor(errorCode(err), MESSAGES));
    } finally {
      setBusy(false);
      if (fileInput.current) fileInput.current.value = '';
    }
  };

  const analyze = async () => {
    if (needTitle()) return;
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

  const reportWords = proposal?.input_mode === 'upload' ? proposal?.report_words || 0 : 0;
  const canAnalyze =
    mode === 'upload' ? reportWords > 0 : Boolean(form.idea_text.trim() || form.problem.trim());
  const source =
    mode === 'upload'
      ? reportWords > 0
        ? `The analysis reads your whole report${reportName ? ` "${reportName}"` : ''} (${reportWords.toLocaleString()} words). The form is not used.`
        : 'Upload your report to analyse it.'
      : 'The analysis reads the form above. An uploaded report is not used.';
  const sdgOptions = lists.sdgs.map((s) => s.sdg_number);
  const sdgName = (n) => lists.sdgs.find((s) => s.sdg_number === n)?.name || '';

  return (
    <Box sx={{ display: 'grid', gap: 2 }}>
      <PageHeader
        title="My idea"
        subtitle="Fill in the form, or upload a proposal or report you already have. The AI compares your idea with past projects."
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
      {status === 'disapproved' && (
        <Alert
          severity="warning"
          data-testid="disapproved-notice"
          action={
            <Button
              color="inherit"
              size="small"
              startIcon={<RestartAltOutlined />}
              onClick={startNewIdea}
            >
              Start a new idea
            </Button>
          }
        >
          Your idea "{proposal.title}" was not approved by the FYP committee.
          {remark && (
            <>
              {' '}
              Committee remark: <em>{remark}</em>
            </>
          )}{' '}
          Talk to your supervisor, then start a new idea.
        </Alert>
      )}
      {previous && !proposal && (
        <Alert severity="info" data-testid="new-idea-notice">
          You are starting a new idea. Your previous idea "{previous.title}" stays in the records.
          Give a title, then fill in the form or upload your report.
        </Alert>
      )}
      {!editable && status !== 'analyzing' && status !== 'disapproved' && (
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
            inputRef={titleInput}
            error={titleError}
            helperText={titleError ? MESSAGES.title_missing : ''}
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

          <Box sx={{ borderBottom: 1, borderColor: 'divider' }}>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 0.5 }}>
              How do you want to give your idea? Choose one.
            </Typography>
            <Tabs
              value={mode}
              onChange={(_, v) => switchMode(v)}
              variant="fullWidth"
              sx={{
                '& .MuiTab-root': {
                  flexDirection: { xs: 'column', sm: 'row' },
                  gap: { xs: 0.25, sm: 1 },
                  px: 1,
                  minWidth: 0,
                },
                '& .MuiTab-icon': { m: 0 },
              }}
            >
              <Tab
                value="form"
                label="Fill in the form"
                icon={<EditNoteOutlined />}
                iconPosition="start"
                disabled={!editable || busy}
              />
              <Tab
                value="upload"
                label="Upload your report"
                icon={<DescriptionOutlined />}
                iconPosition="start"
                disabled={!editable || busy}
              />
            </Tabs>
          </Box>

          {mode === 'upload' && (
            <Box sx={{ display: 'grid', gap: 1.5 }}>
              <Typography variant="body2" color="text.secondary">
                Already have a proposal or report? Upload it and the AI reads all of it (up to about
                120 pages). You do not need to fill in the form.
              </Typography>
              {reportWords > 0 && (
                <Alert severity="info" icon={<DescriptionOutlined />}>
                  Current report: <strong>{reportName || 'uploaded file'}</strong> ·{' '}
                  {reportWords.toLocaleString()} words
                </Alert>
              )}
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
                  onClick={pickFile}
                  disabled={!editable || busy}
                >
                  {reportWords > 0 ? 'Upload a new version' : 'Upload report'}
                </Button>
                <Typography variant="caption" color="text.secondary">
                  PDF, DOCX or TXT, up to {MAX_MB} MB. A scanned PDF (pictures of pages) cannot be
                  read.
                </Typography>
              </Box>
            </Box>
          )}

          {mode === 'form' && (
            <>
              <TextField
                label="Your idea"
                multiline
                minRows={6}
                value={form.idea_text}
                onChange={set('idea_text')}
                disabled={!editable}
                placeholder="What will you build, for whom, and how? A few paragraphs are enough."
              />
              <Box sx={TWO_COLUMNS}>
                <TextField
                  label="Problem it solves"
                  multiline
                  minRows={3}
                  value={form.problem}
                  onChange={set('problem')}
                  disabled={!editable}
                />
                <TextField
                  label="Target users"
                  multiline
                  minRows={3}
                  value={form.users}
                  onChange={set('users')}
                  disabled={!editable}
                  placeholder="e.g. dentists in small clinics"
                />
              </Box>
              <Box sx={TWO_COLUMNS}>
                <TextField
                  label="Main features (one per line)"
                  multiline
                  minRows={3}
                  value={form.features}
                  onChange={set('features')}
                  disabled={!editable}
                  helperText="Optional: the AI also finds the features in your idea text."
                />
                <TextField
                  label="Tools and technology (one per line)"
                  multiline
                  minRows={3}
                  value={form.tools}
                  onChange={set('tools')}
                  disabled={!editable}
                />
              </Box>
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
                      <Chip
                        size="small"
                        label={`SDG ${n}`}
                        {...getItemProps({ index: i })}
                        key={n}
                      />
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
            </>
          )}

          <TextField
            label="Supervisor (optional, one per line)"
            value={form.supervisor}
            onChange={set('supervisor')}
            disabled={!editable}
          />

          {editable && status !== 'analyzing' && (
            <Box sx={{ display: 'grid', gap: 1 }}>
              <Typography variant="body2" color="text.secondary" data-testid="analysis-source">
                {source}
              </Typography>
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
            </Box>
          )}
        </CardContent>
      </Card>
    </Box>
  );
}
