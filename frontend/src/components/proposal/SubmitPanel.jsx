// Student: submit the newest generated version to the committee, then follow the
// decision. Shown under the Generate Proposal page.
import { useEffect, useState } from 'react';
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
  Typography,
} from '@mui/material';
import SendOutlined from '@mui/icons-material/SendOutlined';
import { getDecision, submitProposal } from '../../api/proposals';
import { listProposalVersions } from '../../api/reports';
import { errorCode } from '../../api/client';
import { DECISIONS, when } from './decision';

const DECIDED = Object.keys(DECISIONS);

function DecisionCard({ decision }) {
  const d = DECISIONS[decision.decision];
  return (
    <Box sx={{ display: 'grid', gap: 1.5 }}>
      <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
        <Typography variant="subtitle1" sx={{ fontWeight: 600 }}>
          Committee decision:
        </Typography>
        <Chip color={d.color} label={d.label} />
        <Typography variant="caption" color="text.secondary">
          {when(decision.created_at)}
          {decision.version_reviewed ? ` · on version ${decision.version_reviewed}` : ''}
        </Typography>
      </Box>
      {decision.comments && (
        <Typography sx={{ whiteSpace: 'pre-wrap' }}>{decision.comments}</Typography>
      )}
      {decision.conditions?.length > 0 && (
        <Box>
          <Typography variant="subtitle2">Modifications to make</Typography>
          <Box component="ul" sx={{ m: 0, pl: 2.5 }}>
            {decision.conditions.map((c) => (
              <li key={c}>
                <Typography variant="body2">{c}</Typography>
              </li>
            ))}
          </Box>
        </Box>
      )}
      {decision.decision === 'major_revision' && (
        <Alert
          severity="warning"
          action={
            <Button component={RouterLink} to="/final-scope" color="inherit" size="small">
              Final Scope
            </Button>
          }
        >
          Change your Final Scope (and your idea if needed), generate a new version and submit it
          again.
        </Alert>
      )}
      {decision.decision === 'disapproved' && (
        <Alert
          severity="info"
          action={
            <Button component={RouterLink} to="/idea" color="inherit" size="small">
              Start a new idea
            </Button>
          }
        >
          Talk to your supervisor. Your group can start a new idea.
        </Alert>
      )}
    </Box>
  );
}

export default function SubmitPanel({ proposal, onSubmitted }) {
  const [latest, setLatest] = useState(null);
  const [decision, setDecision] = useState(null);
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const status = proposal.status;

  useEffect(() => {
    listProposalVersions(proposal.id)
      .then((docs) => setLatest(docs.length ? Math.max(...docs.map((d) => d.version)) : null))
      .catch(() => setLatest(null));
    if (DECIDED.includes(status)) {
      getDecision(proposal.id)
        .then(setDecision)
        .catch(() => setDecision(null));
    } else {
      setDecision(null);
    }
  }, [proposal.id, status]);

  const submit = async () => {
    setConfirm(false);
    setBusy(true);
    setError('');
    try {
      onSubmitted(await submitProposal(proposal.id));
    } catch (err) {
      const code = errorCode(err);
      setError(
        code === 'generate_first'
          ? 'Generate the proposal first.'
          : code === 'already_submitted'
            ? 'Already submitted.'
            : 'The proposal could not be submitted. Please try again.',
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card>
      <CardContent sx={{ display: 'grid', gap: 2 }}>
        <Typography variant="h6">Submit to the FYP committee</Typography>
        {error && <Alert severity="error">{error}</Alert>}

        {status === 'generated' && (
          <>
            <Typography variant="body2" color="text.secondary">
              When your group is happy with the newest version, submit it. After that the proposal
              is locked until the committee decides.
            </Typography>
            <Box>
              <Button
                variant="contained"
                startIcon={<SendOutlined />}
                onClick={() => setConfirm(true)}
                disabled={busy || !latest}
              >
                Submit version {latest || ''}
              </Button>
            </Box>
          </>
        )}
        {['scope_confirmed', 'generating'].includes(status) && (
          <Typography variant="body2" color="text.secondary">
            Generate the proposal first; then you can submit it here.
          </Typography>
        )}
        {status === 'submitted' && (
          <Alert severity="info">
            Version {proposal.submitted_version} was submitted on {when(proposal.submitted_at)}. The
            committee will review it; the decision appears here.
          </Alert>
        )}
        {decision && <DecisionCard decision={decision} />}
      </CardContent>

      <Dialog open={confirm} onClose={() => setConfirm(false)}>
        <DialogTitle>Submit version {latest}?</DialogTitle>
        <DialogContent>
          <Typography>
            The committee reviews this version. Your idea, Final Scope and proposal cannot be
            changed until the decision.
          </Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setConfirm(false)}>Cancel</Button>
          <Button variant="contained" onClick={submit}>
            Submit
          </Button>
        </DialogActions>
      </Dialog>
    </Card>
  );
}
