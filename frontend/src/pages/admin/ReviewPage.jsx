// Admin: one proposal for the committee. The submitted proposal (download), the group,
// the Final Scope, the AI review panel, and the decision: record it, or correct it with a
// reason; every decision stays in the history.
import { useCallback, useEffect, useState } from 'react';
import { Link as RouterLink, useParams } from 'react-router-dom';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  FormControlLabel,
  Radio,
  RadioGroup,
  TextField,
  Typography,
} from '@mui/material';
import ArrowBack from '@mui/icons-material/ArrowBack';
import { getFinalScope, getProposal } from '../../api/proposals';
import { getGroup } from '../../api/groups';
import { downloadDocument, listProposalVersions } from '../../api/reports';
import { correctDecision, getDecisionHistory, recordDecision } from '../../api/review';
import { errorCode } from '../../api/client';
import { PageHeader, messageFor, toLines } from '../../components/FormFields';
import { DECISIONS, when } from '../../components/proposal/decision';
import ReviewAIPanel from './ReviewAIPanel';
import ProjectRecordCard from '../../components/proposal/ProjectRecordCard';

const MESSAGES = {
  not_submitted: 'This proposal is not waiting for a decision.',
  no_decision: 'There is no decision to correct.',
  proposal_changed_since_decision:
    'The group has already acted on this decision (for example generated a new version), so it cannot be corrected.',
  validation_error:
    'Comments are required for every decision except a plain accept; a correction needs a reason.',
};

function DecisionForm({ correcting, initial, onSave, onCancel, busy }) {
  const [decision, setDecision] = useState(initial?.decision || '');
  const [comments, setComments] = useState(initial?.comments || '');
  const [conditions, setConditions] = useState((initial?.conditions || []).join('\n'));
  const [reason, setReason] = useState('');
  const needsComments = decision && decision !== 'accepted';
  const ok =
    decision && (!needsComments || comments.trim()) && (!correcting || reason.trim().length >= 5);

  return (
    <Box sx={{ display: 'grid', gap: 2 }}>
      <RadioGroup value={decision} onChange={(e) => setDecision(e.target.value)}>
        {Object.entries(DECISIONS).map(([value, d]) => (
          <FormControlLabel key={value} value={value} control={<Radio />} label={d.label} />
        ))}
      </RadioGroup>
      <TextField
        label={
          needsComments ? 'Comments for the group (required)' : 'Comments for the group (optional)'
        }
        multiline
        minRows={3}
        value={comments}
        onChange={(e) => setComments(e.target.value)}
      />
      {decision === 'accepted_with_modifications' && (
        <TextField
          label="Modifications to make (one per line)"
          multiline
          minRows={2}
          value={conditions}
          onChange={(e) => setConditions(e.target.value)}
        />
      )}
      {correcting && (
        <TextField
          label="Why is the decision corrected? (required, kept in the history)"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
        />
      )}
      <Box sx={{ display: 'flex', gap: 1, justifyContent: 'flex-end' }}>
        {onCancel && <Button onClick={onCancel}>Cancel</Button>}
        <Button
          variant="contained"
          disabled={busy || !ok}
          onClick={() =>
            onSave({
              decision,
              comments: comments.trim(),
              conditions: decision === 'accepted_with_modifications' ? toLines(conditions) : [],
              ...(correcting ? { reason: reason.trim() } : {}),
            })
          }
        >
          {correcting ? 'Save correction' : 'Record decision'}
        </Button>
      </Box>
    </Box>
  );
}

function DecisionRow({ d }) {
  const label = DECISIONS[d.decision];
  return (
    <Box
      sx={{
        display: 'grid',
        gap: 0.5,
        py: 1,
        borderBottom: 1,
        borderColor: 'divider',
        opacity: d.is_current ? 1 : 0.7,
      }}
    >
      <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
        <Chip size="small" color={label?.color || 'default'} label={label?.label || d.decision} />
        {d.is_current && <Chip size="small" variant="outlined" label="Current" />}
        <Typography variant="caption" color="text.secondary">
          {when(d.created_at)}
          {d.version_reviewed ? ` · version ${d.version_reviewed}` : ''}
        </Typography>
      </Box>
      {d.reason && (
        <Typography variant="body2" color="warning.main">
          Correction: {d.reason}
        </Typography>
      )}
      {d.comments && (
        <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap' }}>
          {d.comments}
        </Typography>
      )}
      {d.conditions?.length > 0 && (
        <Typography variant="body2" color="text.secondary">
          Modifications: {d.conditions.join('; ')}
        </Typography>
      )}
    </Box>
  );
}

export default function ReviewPage() {
  const { proposalId } = useParams();
  const id = Number(proposalId);
  const [proposal, setProposal] = useState(null);
  const [group, setGroup] = useState(null);
  const [scope, setScope] = useState(null);
  const [files, setFiles] = useState([]);
  const [history, setHistory] = useState([]);
  const [correcting, setCorrecting] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const p = await getProposal(id);
      setProposal(p);
      const [g, s, docs, h] = await Promise.all([
        getGroup(p.group_id).catch(() => null),
        getFinalScope(id).catch(() => null),
        listProposalVersions(id).catch(() => []),
        getDecisionHistory(id).catch(() => []),
      ]);
      setGroup(g);
      setScope(s);
      setFiles(docs);
      setHistory(h);
    } catch {
      setError('This proposal could not be loaded.');
    }
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  const save = async (body) => {
    setBusy(true);
    setError('');
    try {
      if (correcting) await correctDecision(id, body);
      else await recordDecision(id, body);
      setNotice(
        correcting ? 'Decision corrected.' : 'Decision recorded. The group can see it now.',
      );
      setCorrecting(false);
      await load();
    } catch (err) {
      setError(messageFor(errorCode(err), MESSAGES));
    } finally {
      setBusy(false);
    }
  };

  if (!proposal) return error ? <Alert severity="error">{error}</Alert> : <CircularProgress />;
  const current = history.find((d) => d.is_current);
  const shown = proposal.submitted_version || Math.max(0, ...files.map((f) => f.version));
  const shownFiles = files.filter((f) => f.version === shown);
  const decided = Object.keys(DECISIONS).includes(proposal.status);

  return (
    <Box sx={{ display: 'grid', gap: 2, maxWidth: 1100 }}>
      <Button
        startIcon={<ArrowBack />}
        component={RouterLink}
        to="/admin/review"
        sx={{ justifySelf: 'start' }}
      >
        Review queue
      </Button>
      <PageHeader
        title={proposal.title}
        subtitle={`${group ? group.name : `Group ${proposal.group_id}`} · ${proposal.year}${proposal.submitted_at ? ` · submitted ${when(proposal.submitted_at)}` : ''}`}
        actions={
          <Chip
            color={
              DECISIONS[proposal.status]?.color ||
              (proposal.status === 'submitted' ? 'warning' : 'default')
            }
            label={DECISIONS[proposal.status]?.label || proposal.status.replace(/_/g, ' ')}
          />
        }
      />
      {notice && (
        <Alert severity="success" onClose={() => setNotice('')}>
          {notice}
        </Alert>
      )}
      {error && <Alert severity="error">{error}</Alert>}

      <Box
        sx={{
          display: 'grid',
          gap: 2,
          gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: 'minmax(0, 1fr) minmax(0, 1fr)' },
          alignItems: 'start',
        }}
      >
        <Card>
          <CardContent sx={{ display: 'grid', gap: 1.5 }}>
            <Typography variant="h6">Proposal{shown ? ` (version ${shown})` : ''}</Typography>
            {shownFiles.length ? (
              <Box sx={{ display: 'flex', gap: 1 }}>
                {shownFiles.map((f) => (
                  <Button
                    key={f.id}
                    variant="outlined"
                    onClick={() => downloadDocument(f.id, f.file_name)}
                  >
                    {f.format === 'pdf' ? 'PDF' : 'Word'}
                  </Button>
                ))}
              </Box>
            ) : (
              <Typography color="text.secondary">No generated proposal yet.</Typography>
            )}
            {group && (
              <>
                <Typography variant="subtitle2" sx={{ mt: 1 }}>
                  Members
                </Typography>
                {group.members.map((m) => (
                  <Typography key={m.user_id} variant="body2">
                    {m.full_name} · {m.roll_no}
                    {m.is_leader ? ' (leader)' : ''}
                  </Typography>
                ))}
              </>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardContent sx={{ display: 'grid', gap: 1 }}>
            <Typography variant="h6">Final Scope</Typography>
            {scope ? (
              <>
                <Typography variant="body2" color="text.secondary">
                  Version {scope.version} · SDG {scope.sdg_numbers.join(', ')}
                </Typography>
                <Box component="ul" sx={{ m: 0, pl: 2.5 }}>
                  {(scope.features?.features || []).map((f) => (
                    <li key={f.title}>
                      <Typography variant="body2">
                        {f.title}
                        {f.source === 'suggestion' ? ' (AI suggestion)' : ''}
                      </Typography>
                    </li>
                  ))}
                </Box>
                {scope.objectives?.length > 0 && (
                  <Typography variant="body2" color="text.secondary">
                    Objectives: {scope.objectives.join('; ')}
                  </Typography>
                )}
              </>
            ) : (
              <Typography color="text.secondary">Not confirmed yet.</Typography>
            )}
          </CardContent>
        </Card>
      </Box>

      <ProjectRecordCard proposalId={id} status={proposal.status} />

      <ReviewAIPanel proposalId={id} />

      <Card>
        <CardContent sx={{ display: 'grid', gap: 2 }}>
          <Typography variant="h6">Committee decision</Typography>
          {proposal.status === 'submitted' && !correcting && (
            <DecisionForm busy={busy} onSave={save} />
          )}
          {decided && current && !correcting && (
            <Box>
              <Button onClick={() => setCorrecting(true)}>Correct this decision</Button>
            </Box>
          )}
          {correcting && current && (
            <DecisionForm
              correcting
              initial={current}
              busy={busy}
              onSave={save}
              onCancel={() => setCorrecting(false)}
            />
          )}
          {!['submitted', ...Object.keys(DECISIONS)].includes(proposal.status) && (
            <Typography color="text.secondary">
              The group has not submitted this proposal yet (stage:{' '}
              {proposal.status.replace(/_/g, ' ')}).
            </Typography>
          )}
          {history.length > 0 && (
            <Box>
              <Typography variant="subtitle2">History</Typography>
              {history.map((d) => (
                <DecisionRow key={d.id} d={d} />
              ))}
            </Box>
          )}
        </CardContent>
      </Card>
    </Box>
  );
}
