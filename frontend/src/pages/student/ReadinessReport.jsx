// Readiness Report: what was already built, how similar the idea is, category, SDGs and
// quota. Owner: Member 1. Data: GET /proposals/{id}/report (api/reports.js).
//
// Props: proposalId; onOpenSuggestions() opens the suggestions screen (route set by the frame).
import { useCallback, useEffect, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  Stack,
  Typography,
} from '@mui/material';
import { errorCode, getReport } from '../../api/reports';
import {
  BandChip,
  DimensionBars,
  QuotaAlerts,
  ScoreRing,
  SimilarProjectsTable,
} from '../../components/report/ReportParts';
import { SDG_NAMES, WRAP_CHIP, formatDate } from '../../components/report/labels';

const BAND_ADVICE = {
  safe: 'Little overlap with past projects. You can continue with this idea.',
  warning: 'Some of your features were already built. Strengthen what makes your idea different.',
  high_risk:
    'Very close to a past project. Change or replace the features that were already built before you continue.',
};
const POLL_MS = 3000;

function Section({ title, action, children }) {
  return (
    <Card>
      <CardContent sx={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: 1.5 }}>
        <Stack
          sx={{ justifyContent: 'space-between', alignItems: 'center' }}
          direction="row"
          spacing={1}
        >
          <Typography variant="h6" sx={{ fontSize: 16, fontWeight: 600 }}>
            {title}
          </Typography>
          {action}
        </Stack>
        {children}
      </CardContent>
    </Card>
  );
}

export function ScoreSummary({ report }) {
  const closest = report.similar_projects.find(
    (p) => String(p.past_project_id) === String(report.closest_project_id),
  );
  return (
    <Section
      title="Similarity to past projects"
      action={<BandChip band={report.band} size="medium" />}
    >
      <Stack sx={{ alignItems: 'center' }} direction="row" spacing={2.5}>
        <ScoreRing score={report.score} band={report.band} />
        <Box>
          <Typography variant="body2" color="text.secondary">
            out of 100
          </Typography>
          {closest && (
            <Typography variant="body2">
              Closest: <b>{closest.title}</b>
            </Typography>
          )}
          <Typography variant="body2" sx={{ mt: 1 }}>
            {BAND_ADVICE[report.band]}
          </Typography>
        </Box>
      </Stack>
      {closest?.score_breakdown?.dimensions && (
        <DimensionBars dimensions={closest.score_breakdown.dimensions} />
      )}
      <Typography variant="caption" color="text.secondary">
        Below 40 safe · 40 to 70 warning · 70 and above high risk. Generic features such as login
        are not counted.
      </Typography>
    </Section>
  );
}

function Classification({ classification, warnings }) {
  if (!classification) return null;
  return (
    <Section title="Category and SDGs">
      <Stack useFlexGap sx={{ flexWrap: 'wrap' }} direction="row" spacing={1}>
        <Chip color="primary" label={classification.primary_category} sx={WRAP_CHIP} />
        {classification.secondary_category && (
          <Chip
            variant="outlined"
            label={`Also: ${classification.secondary_category}`}
            sx={WRAP_CHIP}
          />
        )}
      </Stack>
      <Typography variant="body2" color="text.secondary">
        {classification.category_reason}
      </Typography>
      <Stack spacing={1}>
        {classification.sdgs.map((s) => (
          <Box key={s.number}>
            <Typography variant="body2" sx={{ fontWeight: 600 }}>
              SDG {s.number}: {SDG_NAMES[s.number]}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              {s.reason}
            </Typography>
          </Box>
        ))}
      </Stack>
      {classification.student_choice_note && (
        <Alert severity="info">{classification.student_choice_note}</Alert>
      )}
      <QuotaAlerts warnings={warnings} />
    </Section>
  );
}

function IdeaProfile({ profile }) {
  const core = profile.features.filter((f) => !f.is_generic);
  const generic = profile.features.filter((f) => f.is_generic);
  return (
    <Section title="Your idea, as the system understood it">
      <Typography variant="body2">{profile.summary}</Typography>
      <Typography variant="body2">
        <b>Problem:</b> {profile.problem}
      </Typography>
      {profile.target_users.length > 0 && (
        <Typography variant="body2">
          <b>Users:</b> {profile.target_users.join(', ')}
        </Typography>
      )}
      <Box>
        <Typography variant="body2" sx={{ fontWeight: 600, mb: 0.5 }}>
          Core features
        </Typography>
        <Stack useFlexGap sx={{ flexWrap: 'wrap' }} direction="row" spacing={0.75}>
          {core.map((f) => (
            <Chip key={f.name} size="small" label={f.name} sx={WRAP_CHIP} />
          ))}
          {generic.map((f) => (
            <Chip
              key={f.name}
              size="small"
              variant="outlined"
              label={`${f.name} (generic, not counted)`}
              sx={WRAP_CHIP}
            />
          ))}
        </Stack>
      </Box>
    </Section>
  );
}

export default function ReadinessReport({ proposalId, onOpenSuggestions }) {
  const [report, setReport] = useState(null);
  const [state, setState] = useState('loading'); // loading | ready | running | none | error

  const load = useCallback(() => {
    getReport(proposalId)
      .then((data) => {
        setReport(data);
        setState('ready');
      })
      .catch((error) => {
        const code = errorCode(error);
        setState(
          code === 'analysis_running'
            ? 'running'
            : code === 'analysis_not_found'
              ? 'none'
              : 'error',
        );
      });
  }, [proposalId]);

  useEffect(() => {
    load();
  }, [load]);
  useEffect(() => {
    if (state !== 'running') return undefined;
    const timer = setInterval(load, POLL_MS);
    return () => clearInterval(timer);
  }, [state, load]);

  if (state === 'loading')
    return (
      <Box sx={{ display: 'grid', placeItems: 'center', py: 8 }}>
        <CircularProgress />
      </Box>
    );
  if (state === 'running') {
    return (
      <Alert severity="info" icon={<CircularProgress size={20} />}>
        Your idea is being analysed against past projects. This takes about a minute; the report
        opens by itself.
      </Alert>
    );
  }
  if (state === 'none')
    return <Alert severity="info">No analysis yet. Upload your idea and press Analyze.</Alert>;
  if (state === 'error') {
    return (
      <Alert
        severity="error"
        action={
          <Button color="inherit" onClick={load}>
            Try again
          </Button>
        }
      >
        The report could not be loaded.
      </Alert>
    );
  }

  const shown = report.suggestions.length;
  return (
    <Stack spacing={2}>
      <Stack
        useFlexGap
        sx={{ justifyContent: 'space-between', alignItems: 'flex-end', flexWrap: 'wrap' }}
        direction="row"

        spacing={1.5}
      >
        <Box>
          <Typography variant="h5" sx={{ fontWeight: 700 }}>
            Readiness Report
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Analysed {formatDate(report.created_at)}
          </Typography>
        </Box>
        {onOpenSuggestions && (
          <Button variant="contained" onClick={onOpenSuggestions}>
            Review {shown} suggested feature{shown === 1 ? '' : 's'}
          </Button>
        )}
      </Stack>

      {report.no_similar_project && (
        <Alert severity="success">
          No closely related past project was found. Your idea looks new for this department.
        </Alert>
      )}
      {report.similar_idea_in_batch && (
        <Alert severity="info">
          Another group in this batch has a similar idea. Make your distinctive features clear in
          the proposal.
        </Alert>
      )}

      <Box
        sx={{
          display: 'grid',
          gap: 2,
          gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: '340px minmax(0, 1fr)' },
          alignItems: 'start',
        }}
      >
        <Stack spacing={2}>
          <ScoreSummary report={report} />
          <Classification classification={report.classification} warnings={report.quota_warnings} />
        </Stack>
        <Stack spacing={2} sx={{ minWidth: 0 }}>
          <Section title="Similar past projects">
            <Typography variant="body2" color="text.secondary">
              Open a project to see which of your features it already has, with the words from its
              abstract. Abstracts are short, so "Not found" means not described, not certainly
              missing.
            </Typography>
            <SimilarProjectsTable projects={report.similar_projects} />
          </Section>
          <IdeaProfile profile={report.idea_profile} />
        </Stack>
      </Box>
    </Stack>
  );
}
