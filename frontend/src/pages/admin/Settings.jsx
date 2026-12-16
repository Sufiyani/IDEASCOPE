// Admin: the settings the system really uses. Similarity weights and risk bands stay in
// code on purpose (changing them would make older reports incomparable).
import { useEffect, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  IconButton,
  LinearProgress,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import AddOutlined from '@mui/icons-material/AddOutlined';
import DeleteOutlined from '@mui/icons-material/DeleteOutlined';
import { listSettings, updateSetting } from '../../api/settings';
import { PageHeader } from '../../components/FormFields';

// same as backend app/docgen/gantt.py DEFAULT_MILESTONES (used when the setting is empty)
const DEFAULT_MILESTONES = [
  { name: 'Proposal Defense', week: 3 },
  { name: 'Technical Documents', week: 10 },
  { name: 'Mid Year Evaluation', week: 18 },
  { name: 'Final Defense', week: 34 },
];

const NUMBERS = [
  {
    key: 'academic_year',
    label: 'Academic year',
    help: 'Year given to new proposals and shown on the quota page.',
    min: 2020,
    max: 2100,
  },
  {
    key: 'max_group_size',
    label: 'Students per group',
    help: 'Largest group size.',
    min: 1,
    max: 8,
  },
  {
    key: 'dedupe_threshold',
    label: 'Duplicate threshold (0–100)',
    help: 'Excel import: a project this similar to one of the same batch is skipped as a repeat.',
    min: 50,
    max: 100,
  },
];

export default function Settings() {
  const [values, setValues] = useState(null);
  const [milestones, setMilestones] = useState([]);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    listSettings()
      .then((rows) => {
        const map = Object.fromEntries(rows.map((r) => [r.key, r.value]));
        setValues(map);
        setMilestones(
          Array.isArray(map.fyp_milestones) && map.fyp_milestones.length
            ? map.fyp_milestones
            : DEFAULT_MILESTONES,
        );
        if (map.academic_year === undefined) map.academic_year = new Date().getFullYear();
      })
      .catch(() => setError('The settings could not be loaded.'));
  }, []);

  if (!values) return error ? <Alert severity="error">{error}</Alert> : <LinearProgress />;

  const bad = NUMBERS.filter((n) => {
    const v = Number(values[n.key]);
    return values[n.key] !== undefined && (!Number.isInteger(v) || v < n.min || v > n.max);
  });
  const badMilestone = milestones.some(
    (m) => !String(m.name || '').trim() || !(Number(m.week) >= 1 && Number(m.week) <= 52),
  );

  const save = async () => {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await Promise.all([
        ...NUMBERS.filter((n) => values[n.key] !== undefined && values[n.key] !== '').map((n) =>
          updateSetting(n.key, Number(values[n.key])),
        ),
        updateSetting(
          'fyp_milestones',
          [...milestones]
            .map((m) => ({ name: m.name.trim(), week: Number(m.week) }))
            .sort((a, b) => a.week - b.week),
        ),
      ]);
      setNotice('Settings saved.');
    } catch {
      setError('The settings could not be saved.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <Box sx={{ display: 'grid', gap: 2 }}>
      <PageHeader
        title="Settings"
        subtitle="System settings used by groups, the Excel import and proposal generation."
      />
      {notice && (
        <Alert severity="success" onClose={() => setNotice('')}>
          {notice}
        </Alert>
      )}
      {error && <Alert severity="error">{error}</Alert>}
      <Card>
        <CardContent
          sx={{
            display: 'grid',
            gap: 2.5,
            alignItems: 'start',
            // the three numbers side by side from tablet width up
            gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: 'repeat(3, minmax(0, 1fr))' },
          }}
        >
          {NUMBERS.map((n) => (
            <TextField
              key={n.key}
              type="number"
              label={n.label}
              helperText={n.help}
              value={values[n.key] ?? ''}
              error={bad.includes(n)}
              onChange={(e) => setValues({ ...values, [n.key]: e.target.value })}
              slotProps={{ htmlInput: { min: n.min, max: n.max } }}
            />
          ))}
        </CardContent>
      </Card>
      <Card>
        <CardContent sx={{ display: 'grid', gap: 1.5 }}>
          <Typography variant="h6">FYP milestones</Typography>
          <Typography variant="body2" color="text.secondary">
            Week numbers from the start of the FYP. They appear as milestones in every generated
            Gantt chart.
          </Typography>
          {milestones.map((m, i) => (
            <Box
              key={i}
              sx={{
                display: 'grid',
                gap: 1,
                gridTemplateColumns: 'minmax(0, 1fr) 6.5rem auto',
                alignItems: 'center',
              }}
            >
              <TextField
                size="small"
                label="Milestone"
                value={m.name}
                onChange={(e) =>
                  setMilestones(
                    milestones.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)),
                  )
                }
              />
              <TextField
                size="small"
                type="number"
                label="Week"
                value={m.week}
                onChange={(e) =>
                  setMilestones(
                    milestones.map((x, j) => (j === i ? { ...x, week: e.target.value } : x)),
                  )
                }
                slotProps={{ htmlInput: { min: 1, max: 52 } }}
              />
              <Tooltip title="Remove">
                <IconButton onClick={() => setMilestones(milestones.filter((_, j) => j !== i))}>
                  <DeleteOutlined />
                </IconButton>
              </Tooltip>
            </Box>
          ))}
          <Button
            startIcon={<AddOutlined />}
            sx={{ justifySelf: 'start' }}
            onClick={() => setMilestones([...milestones, { name: '', week: '' }])}
          >
            Add milestone
          </Button>
        </CardContent>
      </Card>
      <Alert severity="info">
        Similarity weights and risk bands are fixed in the code, so every report is scored the same
        way.
      </Alert>
      <Box sx={{ display: 'flex', justifyContent: 'flex-end' }}>
        <Button
          variant="contained"
          onClick={save}
          disabled={busy || bad.length > 0 || badMilestone}
        >
          Save settings
        </Button>
      </Box>
    </Box>
  );
}
