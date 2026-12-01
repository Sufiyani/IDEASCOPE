// Suggested features: the student accepts, rejects or modifies each one before the Final Scope.
// Owner: Member 1. Data: GET /proposals/{id}/report (suggestions + status),
// PATCH /proposals/{id}/suggestions/{sid}.
//
// Props: proposalId; onContinue() opens the Final Scope screen (Member 3's).
import { useCallback, useEffect, useState } from 'react';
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
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import { decideSuggestion, errorCode, getReport } from '../../api/reports';
import { DECISION, SUGGESTION_KIND } from '../../components/report/labels';

const EDITABLE = 'analyzed';

function SuggestionCard({ suggestion, locked, busy, onDecide, onModify }) {
  const s = suggestion;
  const decision = DECISION[s.status] || DECISION.pending;
  return (
    <Card
      variant="outlined"
      sx={{
        display: 'flex',
        flexDirection: 'column',
        borderColor:
          s.status === 'accepted'
            ? 'success.light'
            : s.status === 'modified'
              ? 'info.light'
              : 'divider',
        opacity: s.status === 'rejected' ? 0.7 : 1,
      }}
    >
      <CardContent sx={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: 1, flex: 1 }}>
        <Stack
          sx={{ justifyContent: 'space-between', alignItems: 'center' }}
          direction="row"
          spacing={1}
        >
          <Typography
            variant="overline"
            color="secondary"
            sx={{ lineHeight: 1.4, fontWeight: 600 }}
          >
            {SUGGESTION_KIND[s.kind] || s.kind}
          </Typography>
          <Chip
            size="small"
            color={decision.color}
            label={decision.label}
            variant={s.status === 'pending' ? 'outlined' : 'filled'}
          />
        </Stack>
        <Typography variant="subtitle1" sx={{ fontWeight: 600, lineHeight: 1.3 }}>
          {s.title}
        </Typography>
        <Typography variant="body2">{s.description}</Typography>
        {s.status === 'modified' && s.modified_text && (
          <Alert severity="info" icon={false} sx={{ py: 0 }}>
            <b>Your version:</b> {s.modified_text}
          </Alert>
        )}
        <Typography variant="body2" color="text.secondary">
          <b>Why:</b> {s.reason}
        </Typography>
        {s.related_feature && (
          <Typography variant="body2" color="text.secondary">
            <b>Changes your feature:</b> {s.related_feature}
          </Typography>
        )}
        <Stack useFlexGap sx={{ flexWrap: 'wrap' }} direction="row" spacing={0.75}>
          <Chip size="small" variant="outlined" label={`Difficulty: ${s.difficulty}`} />
          {s.resources.map((r) => (
            <Chip key={r} size="small" variant="outlined" label={r} />
          ))}
        </Stack>
        {s.risk && (
          <Typography variant="caption" color="text.secondary">
            <b>Risk:</b> {s.risk}
          </Typography>
        )}
      </CardContent>
      {!locked && (
        <Stack useFlexGap direction="row" spacing={1} sx={{ flexWrap: 'wrap', px: 2, pb: 2 }}>
          {s.status === 'pending' ? (
            <>
              <Button
                size="small"
                variant="contained"
                disabled={busy}
                onClick={() => onDecide(s, 'accepted')}
              >
                Accept
              </Button>
              <Button size="small" variant="outlined" disabled={busy} onClick={() => onModify(s)}>
                Modify
              </Button>
              <Button
                size="small"
                variant="outlined"
                color="inherit"
                disabled={busy}
                onClick={() => onDecide(s, 'rejected')}
              >
                Reject
              </Button>
            </>
          ) : (
            <Button
              size="small"
              variant="text"
              disabled={busy}
              onClick={() => onDecide(s, 'pending')}
            >
              Change decision
            </Button>
          )}
        </Stack>
      )}
    </Card>
  );
}

function ModifyDialog({ suggestion, onCancel, onSave }) {
  const [text, setText] = useState(suggestion?.modified_text || suggestion?.title || '');
  useEffect(() => {
    setText(suggestion?.modified_text || suggestion?.title || '');
  }, [suggestion]);
  return (
    <Dialog open={Boolean(suggestion)} onClose={onCancel} fullWidth maxWidth="sm">
      <DialogTitle>Modify suggestion</DialogTitle>
      <DialogContent>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Write the feature the way your group wants to build it. It goes into your Final Scope.
        </Typography>
        <TextField
          id="modified-text"
          autoFocus
          fullWidth
          multiline
          minRows={3}
          label="Your version"
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
      </DialogContent>
      <DialogActions>
        <Button onClick={onCancel}>Cancel</Button>
        <Button variant="contained" disabled={!text.trim()} onClick={() => onSave(text.trim())}>
          Save
        </Button>
      </DialogActions>
    </Dialog>
  );
}

export default function Suggestions({ proposalId, onContinue }) {
  const [items, setItems] = useState([]);
  const [status, setStatus] = useState(null);
  const [state, setState] = useState('loading');
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState(null);
  const [message, setMessage] = useState('');

  const load = useCallback(() => {
    getReport(proposalId)
      .then((r) => {
        setItems(r.suggestions);
        setStatus(r.proposal_status);
        setState('ready');
      })
      .catch((e) => setState(errorCode(e) === 'analysis_not_found' ? 'none' : 'error'));
  }, [proposalId]);
  useEffect(() => {
    load();
  }, [load]);

  const decide = (s, newStatus, text) => {
    setBusy(true);
    setMessage('');
    decideSuggestion(proposalId, s.id, newStatus, text)
      .then((updated) => setItems((all) => all.map((x) => (x.id === updated.id ? updated : x))))
      .catch((e) => {
        const code = errorCode(e);
        if (code === 'suggestions_locked') {
          setStatus('locked');
          setMessage('Your Final Scope is confirmed, so suggestions can no longer change.');
        } else setMessage('The decision was not saved. Please try again.');
      })
      .finally(() => {
        setBusy(false);
        setEditing(null);
      });
  };

  if (state === 'loading')
    return (
      <Box sx={{ display: 'grid', placeItems: 'center', py: 8 }}>
        <CircularProgress />
      </Box>
    );
  if (state === 'none')
    return (
      <Alert severity="info">No analysis yet. Upload your idea and press Analyze first.</Alert>
    );
  if (state === 'error')
    return (
      <Alert
        severity="error"
        action={
          <Button color="inherit" onClick={load}>
            Try again
          </Button>
        }
      >
        Suggestions could not be loaded.
      </Alert>
    );

  const locked = status !== EDITABLE;
  const count = (st) => items.filter((s) => s.status === st).length;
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
            Suggested features
          </Typography>
          <Typography variant="body2" color="text.secondary">
            AI suggestions to make your project different from past projects. You decide which ones
            to keep.
          </Typography>
        </Box>
        {onContinue && !locked && (
          <Button variant="contained" onClick={onContinue}>
            Continue to Final Scope
          </Button>
        )}
      </Stack>

      <Stack useFlexGap sx={{ flexWrap: 'wrap' }} direction="row" spacing={1}>
        <Chip color="success" label={`${count('accepted')} accepted`} />
        <Chip color="info" label={`${count('modified')} modified`} />
        <Chip variant="outlined" label={`${count('rejected')} rejected`} />
        <Chip variant="outlined" label={`${count('pending')} not decided`} />
      </Stack>
      {locked && (
        <Alert severity="info">
          Your Final Scope is confirmed. These decisions are shown for reference.
        </Alert>
      )}
      {!locked && count('pending') > 0 && (
        <Typography variant="body2" color="text.secondary">
          Suggestions you do not decide on are left out of the Final Scope.
        </Typography>
      )}
      {message && (
        <Alert severity="warning" onClose={() => setMessage('')}>
          {message}
        </Alert>
      )}
      {items.length === 0 && <Alert severity="info">There are no suggestions for this idea.</Alert>}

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
        {items.map((s) => (
          <SuggestionCard
            key={s.id}
            suggestion={s}
            locked={locked}
            busy={busy}
            onDecide={(x, st) => decide(x, st)}
            onModify={setEditing}
          />
        ))}
      </Box>

      <ModifyDialog
        suggestion={editing}
        onCancel={() => setEditing(null)}
        onSave={(text) => decide(editing, 'modified', text)}
      />
    </Stack>
  );
}
