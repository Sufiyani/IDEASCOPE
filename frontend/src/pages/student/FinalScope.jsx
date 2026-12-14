// Student: confirm the Final Scope after the Readiness Report. Features start from the
// idea's own features plus the accepted/modified AI suggestions; category and SDGs start
// from the AI suggestion. Quota levels are shown next to each choice. Saving sets the
// proposal to scope_confirmed, which unlocks proposal generation.
import { useEffect, useMemo, useState } from 'react';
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
  IconButton,
  MenuItem,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import AddOutlined from '@mui/icons-material/AddOutlined';
import DeleteOutlined from '@mui/icons-material/DeleteOutlined';
import useMyProposal from '../../hooks/useMyProposal';
import { confirmFinalScope, getFinalScope } from '../../api/proposals';
import { getReport } from '../../api/reports';
import { getQuotaStatus } from '../../api/quotas';
import { errorCode } from '../../api/client';
import { PageHeader, messageFor } from '../../components/FormFields';

const ALLOWED = ['analyzed', 'scope_confirmed', 'generated', 'major_revision'];
// same limits as the backend (schemas/proposals.py); a whole report can list many
const MAX_FEATURES = 30;
const MAX_OBJECTIVES = 20;

const MESSAGES = {
  analysis_required: 'Analyse your idea first; the Final Scope comes after the Readiness Report.',
  unknown_category: 'Choose a category from the list.',
  unknown_sdg: 'Choose SDGs from the list.',
  validation_error: `Check the features and objectives: each feature needs a title, titles must differ, at most ${MAX_FEATURES} features and ${MAX_OBJECTIVES} objectives.`,
};

const LEVEL = {
  full: { color: 'error', text: 'Full' },
  near_full: { color: 'warning', text: 'Nearly full' },
};

function levelChip(row) {
  const level = row && LEVEL[row.level];
  return level ? <Chip size="small" color={level.color} label={level.text} sx={{ ml: 1 }} /> : null;
}

// The features to start from: the form's own list when the students filled it in; with an
// uploaded report (or an empty list) the features the AI read from the idea or report.
function startFeatures(proposal, report) {
  const rows = [];
  const own = proposal.input_mode === 'upload' ? [] : (proposal.form_data || {}).features || [];
  (Array.isArray(own) ? own : String(own).split('\n'))
    .map((t) => String(t).trim())
    .filter(Boolean)
    .forEach((title) => rows.push({ title, description: '', source: 'student' }));
  if (!rows.length) {
    ((report?.idea_profile || {}).features || [])
      .filter((f) => f.name && f.name.trim())
      .forEach((f) =>
        rows.push({ title: f.name.trim(), description: f.description || '', source: 'student' }),
      );
  }
  (report?.suggestions || [])
    .filter((s) => s.status === 'accepted' || s.status === 'modified')
    .forEach((s) =>
      rows.push({
        title: s.title,
        description: s.status === 'modified' ? s.modified_text || '' : s.description || '',
        source: 'suggestion',
      }),
    );
  return rows.length ? rows : [{ title: '', description: '', source: 'student' }];
}

export default function FinalScope() {
  const navigate = useNavigate();
  const { proposal, state } = useMyProposal();
  const [quota, setQuota] = useState(null);
  const [report, setReport] = useState(null);
  const [existing, setExisting] = useState(null);
  const [features, setFeatures] = useState([]);
  const [objectives, setObjectives] = useState('');
  const [primary, setPrimary] = useState('');
  const [secondary, setSecondary] = useState('');
  const [sdgs, setSdgs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!proposal || !ALLOWED.includes(proposal.status)) {
      if (state !== 'loading') setLoading(false);
      return;
    }
    (async () => {
      try {
        const [q, r, scope] = await Promise.all([
          getQuotaStatus(proposal.year),
          getReport(proposal.id).catch(() => null),
          getFinalScope(proposal.id).catch(() => null),
        ]);
        setQuota(q);
        setReport(r);
        setExisting(scope);
        const byName = (name) => q.categories.find((c) => c.name === name)?.category_id || '';
        if (scope) {
          setFeatures(
            (scope.features?.features || []).map((f) => ({
              title: f.title,
              description: f.description || '',
              source: f.source || 'student',
            })),
          );
          setObjectives((scope.objectives || []).join('\n'));
          setPrimary(scope.primary_category_id);
          setSecondary(scope.secondary_category_id || '');
          setSdgs(scope.sdg_numbers || []);
        } else {
          setFeatures(startFeatures(proposal, r));
          setObjectives(((r?.idea_profile || {}).objectives || []).join('\n'));
          setPrimary(
            byName(r?.classification?.primary_category) || byName(proposal.form_data?.category),
          );
          setSecondary(byName(r?.classification?.secondary_category));
          setSdgs(
            (r?.classification?.sdgs || []).map((s) => Number(s.number)).filter(Boolean).length
              ? r.classification.sdgs.map((s) => Number(s.number))
              : (proposal.form_data?.sdgs || []).map(Number),
          );
        }
      } catch {
        setError('The Final Scope could not be loaded.');
      } finally {
        setLoading(false);
      }
    })();
  }, [proposal, state]);

  const catRow = useMemo(
    () => (id) => quota?.categories.find((c) => c.category_id === Number(id)),
    [quota],
  );
  const sdgRow = useMemo(() => (n) => quota?.sdgs.find((s) => s.sdg_number === Number(n)), [quota]);

  if (state === 'loading' || loading) return <CircularProgress />;
  if (!proposal || !ALLOWED.includes(proposal.status)) {
    return (
      <Box sx={{ display: 'grid', gap: 2, maxWidth: 760 }}>
        <PageHeader title="Final Scope" />
        <Alert
          severity="info"
          action={
            <Button component={RouterLink} to={proposal ? '/report' : '/idea'}>
              Open
            </Button>
          }
        >
          {proposal?.status === 'analyzing'
            ? 'Your idea is still being analysed.'
            : proposal && !['draft'].includes(proposal.status)
              ? `The Final Scope is locked at this stage (${proposal.status.replace(/_/g, ' ')}).`
              : 'Analyse your idea first. The Final Scope comes after the Readiness Report.'}
        </Alert>
      </Box>
    );
  }

  const setFeature = (i, key, value) =>
    setFeatures(features.map((f, j) => (j === i ? { ...f, [key]: value } : f)));
  const titles = features.map((f) => f.title.trim().toLowerCase());
  const duplicate = titles.some((t, i) => t && titles.indexOf(t) !== i);
  const featureCount = features.filter((f) => f.title.trim()).length;
  const objectiveCount = objectives.split('\n').filter((o) => o.trim()).length;
  const limitProblems = [
    featureCount > MAX_FEATURES &&
      `You have ${featureCount} features; at most ${MAX_FEATURES}. Remove ${featureCount - MAX_FEATURES}.`,
    objectiveCount > MAX_OBJECTIVES &&
      `You have ${objectiveCount} objectives; at most ${MAX_OBJECTIVES}. Remove ${objectiveCount - MAX_OBJECTIVES}.`,
  ].filter(Boolean);
  const ready =
    featureCount > 0 && primary && sdgs.length > 0 && !duplicate && limitProblems.length === 0;
  const fullWarnings = [
    catRow(primary)?.level === 'full' &&
      `The category "${catRow(primary).name}" is full this year.`,
    ...sdgs.filter((n) => sdgRow(n)?.level === 'full').map((n) => `SDG ${n} is full this year.`),
  ].filter(Boolean);

  const submit = async () => {
    setBusy(true);
    setError('');
    try {
      await confirmFinalScope(proposal.id, {
        primary_category_id: Number(primary),
        secondary_category_id: secondary ? Number(secondary) : null,
        sdg_numbers: sdgs,
        objectives: objectives
          .split('\n')
          .map((o) => o.trim())
          .filter(Boolean),
        features: {
          features: features
            .filter((f) => f.title.trim())
            .map((f) => ({
              title: f.title.trim(),
              description: f.description.trim(),
              source: f.source,
            })),
        },
      });
      navigate('/proposal');
    } catch (err) {
      setError(messageFor(errorCode(err), MESSAGES));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Box sx={{ display: 'grid', gap: 2, maxWidth: 880 }}>
      <PageHeader
        title="Final Scope"
        subtitle="Confirm what your project will deliver. The proposal is written from this."
      />
      {existing && (
        <Alert severity="info">
          Confirmed before (version {existing.version}). Saving again creates version{' '}
          {existing.version + 1}; generate the proposal again afterwards.
        </Alert>
      )}
      {error && <Alert severity="error">{error}</Alert>}

      <Card>
        <CardContent sx={{ display: 'grid', gap: 2 }}>
          <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <Typography variant="h6">Features</Typography>
            <Typography variant="body2" color="text.secondary">
              {features.filter((f) => f.title.trim()).length} / {MAX_FEATURES}
            </Typography>
          </Box>
          {features.map((f, i) => (
            <Box
              key={i}
              sx={{
                display: 'grid',
                gap: 1,
                gridTemplateColumns: 'minmax(0, 1fr) auto',
                alignItems: 'start',
                p: 1.5,
                borderRadius: 2,
                bgcolor: f.source === 'suggestion' ? 'action.hover' : 'transparent',
                border: 1,
                borderColor: 'divider',
              }}
            >
              <TextField
                size="small"
                label="Feature"
                value={f.title}
                onChange={(e) => setFeature(i, 'title', e.target.value)}
                error={
                  Boolean(f.title.trim()) && titles.indexOf(f.title.trim().toLowerCase()) !== i
                }
                slotProps={{ htmlInput: { maxLength: 200 } }}
              />
              <Tooltip title="Remove">
                <IconButton onClick={() => setFeatures(features.filter((_, j) => j !== i))}>
                  <DeleteOutlined />
                </IconButton>
              </Tooltip>
              <TextField
                size="small"
                label="Short description (optional)"
                value={f.description}
                onChange={(e) => setFeature(i, 'description', e.target.value)}
                multiline
                sx={{ gridColumn: '1 / 2' }}
                slotProps={{ htmlInput: { maxLength: 2000 } }}
              />
              <Chip
                size="small"
                label={f.source === 'suggestion' ? 'AI suggestion' : 'Your idea'}
                color={f.source === 'suggestion' ? 'secondary' : 'default'}
                variant="outlined"
                sx={{ justifySelf: 'start', gridColumn: '1 / 2' }}
              />
            </Box>
          ))}
          {duplicate && <Alert severity="warning">Two features have the same title.</Alert>}
          {featureCount > MAX_FEATURES && (
            <Alert severity="error">
              You have {featureCount} features; at most {MAX_FEATURES}. Remove{' '}
              {featureCount - MAX_FEATURES}.
            </Alert>
          )}
          <Button
            startIcon={<AddOutlined />}
            sx={{ justifySelf: 'start' }}
            disabled={features.length >= MAX_FEATURES}
            onClick={() =>
              setFeatures([...features, { title: '', description: '', source: 'student' }])
            }
          >
            Add feature
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardContent sx={{ display: 'grid', gap: 2 }}>
          <Typography variant="h6">Objectives</Typography>
          <TextField
            multiline
            minRows={3}
            value={objectives}
            onChange={(e) => setObjectives(e.target.value)}
            placeholder="One objective per line"
            error={objectiveCount > MAX_OBJECTIVES}
            helperText={
              objectiveCount > MAX_OBJECTIVES
                ? `You have ${objectiveCount} objectives; at most ${MAX_OBJECTIVES}. Remove ${objectiveCount - MAX_OBJECTIVES}.`
                : `${objectiveCount} of at most ${MAX_OBJECTIVES}. The AI's reading of your idea is filled in to start with.`
            }
          />
        </CardContent>
      </Card>

      <Card>
        <CardContent sx={{ display: 'grid', gap: 2 }}>
          <Typography variant="h6">Category and SDGs</Typography>
          {report?.classification?.primary_category && (
            <Typography variant="body2" color="text.secondary">
              AI suggestion: {report.classification.primary_category}
              {report.classification.sdgs?.length
                ? ` · SDG ${report.classification.sdgs.map((s) => s.number).join(', ')}`
                : ''}
            </Typography>
          )}
          <Box
            sx={{
              display: 'grid',
              gap: 2,
              gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: '1fr 1fr' },
            }}
          >
            <TextField
              select
              required
              label="Primary category"
              value={primary}
              onChange={(e) => setPrimary(e.target.value)}
            >
              {quota.categories.map((c) => (
                <MenuItem key={c.category_id} value={c.category_id}>
                  {c.name}
                  {levelChip(c)}
                </MenuItem>
              ))}
            </TextField>
            <TextField
              select
              label="Secondary category (optional)"
              value={secondary}
              onChange={(e) => setSecondary(e.target.value)}
            >
              <MenuItem value="">None</MenuItem>
              {quota.categories
                .filter((c) => c.category_id !== Number(primary))
                .map((c) => (
                  <MenuItem key={c.category_id} value={c.category_id}>
                    {c.name}
                  </MenuItem>
                ))}
            </TextField>
          </Box>
          <Autocomplete
            multiple
            options={quota.sdgs.map((s) => s.sdg_number)}
            value={sdgs}
            onChange={(_, v) => setSdgs(v)}
            getOptionLabel={(n) => `SDG ${n}: ${sdgRow(n)?.name || ''}`}
            renderOption={(props, n) => (
              <li {...props} key={n}>
                SDG {n}: {sdgRow(n)?.name}
                {levelChip(sdgRow(n))}
              </li>
            )}
            renderValue={(value, getItemProps) =>
              value.map((n, i) => (
                <Chip
                  size="small"
                  label={`SDG ${n}`}
                  color={LEVEL[sdgRow(n)?.level]?.color || 'default'}
                  {...getItemProps({ index: i })}
                  key={n}
                />
              ))
            }
            renderInput={(params) => (
              <TextField
                {...params}
                required
                label="SDGs"
                helperText="Every SDG you choose counts toward this year's quota."
              />
            )}
          />
          {fullWarnings.length > 0 && (
            <Alert severity="warning">
              {fullWarnings.join(' ')} The committee may ask for a change; consider another choice.
            </Alert>
          )}
        </CardContent>
      </Card>

      {limitProblems.length > 0 && (
        <Alert severity="error" data-testid="scope-limits">
          {limitProblems.join(' ')}
        </Alert>
      )}
      <Box sx={{ display: 'flex', justifyContent: 'flex-end', gap: 1 }}>
        <Button component={RouterLink} to="/suggestions">
          Back to suggestions
        </Button>
        <Button variant="contained" onClick={submit} disabled={busy || !ready}>
          Confirm Final Scope
        </Button>
      </Box>
    </Box>
  );
}
