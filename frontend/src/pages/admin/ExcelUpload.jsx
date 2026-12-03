// Admin: upload the abstracts Excel of a batch. Year + semester make the batch label
// (2023F / 2023S), so labels never differ in spelling. After the upload the page follows
// the import and then the AI processing of the new projects.
import { useEffect, useRef, useState } from 'react';
import { Link as RouterLink } from 'react-router-dom';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  LinearProgress,
  MenuItem,
  TextField,
  Typography,
} from '@mui/material';
import UploadFileOutlined from '@mui/icons-material/UploadFileOutlined';
import { getImport, importExcel, listBatches, listPastProjects } from '../../api/abstracts';
import { errorCode } from '../../api/client';
import { PageHeader, messageFor } from '../../components/FormFields';

const MESSAGES = {
  invalid_batch_label: 'Choose the year and semester again.',
  import_failed: 'The file could not be saved on the server. Try again.',
};
const THIS_YEAR = new Date().getFullYear();
const YEARS = Array.from({ length: THIS_YEAR - 2015 + 2 }, (_, i) => THIS_YEAR + 1 - i);

function Stat({ label, value, color }) {
  return (
    <Box sx={{ p: 1.5, borderRadius: 2, bgcolor: 'action.hover', minWidth: 120 }}>
      <Typography variant="h6" color={color}>
        {value}
      </Typography>
      <Typography variant="caption" color="text.secondary">
        {label}
      </Typography>
    </Box>
  );
}

export default function ExcelUpload() {
  const [year, setYear] = useState(THIS_YEAR - 1);
  const [term, setTerm] = useState('F');
  const [file, setFile] = useState(null);
  const [batches, setBatches] = useState([]);
  const [job, setJob] = useState(null); // the import record
  const [progress, setProgress] = useState(null); // batch counts after the import
  const [earlier, setEarlier] = useState(0);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const input = useRef(null);
  const batch = `${year}${term}`;
  const existing = batches.find((b) => b.batch === batch);

  useEffect(() => {
    listBatches()
      .then(setBatches)
      .catch(() => {});
  }, []);

  // follow the import, then the AI processing of the batch
  useEffect(() => {
    if (!job) return undefined;
    const t = setInterval(async () => {
      try {
        if (!['completed', 'failed'].includes(job.status)) {
          setJob(await getImport(job.id));
          return;
        }
        const all = await listBatches();
        setBatches(all);
        const row = all.find((b) => b.batch === job.batch);
        setProgress(row || null);
        const review = await listPastProjects({ batch: job.batch, needs_review: true, limit: 500 });
        setEarlier(review.filter((p) => p.duplicate_of_id).length);
        if (job.status === 'failed' || (row && row.in_progress === 0)) clearInterval(t);
      } catch {
        /* try again on the next tick */
      }
    }, 3000);
    return () => clearInterval(t);
  }, [job]);

  const upload = async () => {
    setBusy(true);
    setError('');
    setProgress(null);
    try {
      setJob(await importExcel(file, batch));
    } catch (err) {
      setError(messageFor(errorCode(err), MESSAGES));
    } finally {
      setBusy(false);
    }
  };

  const importing = job && !['completed', 'failed'].includes(job.status);
  const aiDone = progress && progress.in_progress === 0;

  return (
    <Box sx={{ display: 'grid', gap: 2, maxWidth: 820 }}>
      <PageHeader
        title="Excel upload"
        subtitle="Add the past projects of one batch. Same format as the 2022F file: Project Title, Project Abstract, SDG and category columns."
      />
      {error && <Alert severity="error">{error}</Alert>}

      <Card>
        <CardContent sx={{ display: 'grid', gap: 2.5 }}>
          <Box
            sx={{
              display: 'grid',
              gap: 2,
              gridTemplateColumns: { xs: 'minmax(0, 1fr)', sm: '1fr 1fr auto' },
              alignItems: 'center',
            }}
          >
            <TextField
              select
              label="Year"
              value={year}
              onChange={(e) => setYear(e.target.value)}
              disabled={Boolean(importing)}
            >
              {YEARS.map((y) => (
                <MenuItem key={y} value={y}>
                  {y}
                </MenuItem>
              ))}
            </TextField>
            <TextField
              select
              label="Semester"
              value={term}
              onChange={(e) => setTerm(e.target.value)}
              disabled={Boolean(importing)}
            >
              <MenuItem value="F">Fall</MenuItem>
              <MenuItem value="S">Spring</MenuItem>
            </TextField>
            <Chip color="primary" label={`Batch ${batch}`} sx={{ fontWeight: 600 }} />
          </Box>
          {existing && (
            <Alert severity="warning">
              Batch {batch} already has {existing.total} projects. Projects repeated inside the
              batch are skipped; check that this is not the same file again.
            </Alert>
          )}
          <Box sx={{ display: 'flex', gap: 1.5, alignItems: 'center', flexWrap: 'wrap' }}>
            <input
              ref={input}
              type="file"
              hidden
              accept=".xlsx,.xls,.csv"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
            />
            <Button
              variant="outlined"
              startIcon={<UploadFileOutlined />}
              onClick={() => input.current?.click()}
              disabled={Boolean(importing)}
            >
              Choose Excel file
            </Button>
            <Typography
              variant="body2"
              color={file ? 'text.primary' : 'text.secondary'}
              sx={{ minWidth: 0, overflowWrap: 'anywhere' }}
            >
              {file ? file.name : 'No file chosen (.xlsx, .xls or .csv)'}
            </Typography>
          </Box>
          <Box sx={{ display: 'flex', justifyContent: 'flex-end' }}>
            <Button
              variant="contained"
              onClick={upload}
              disabled={!file || busy || Boolean(importing)}
            >
              Upload {batch}
            </Button>
          </Box>
        </CardContent>
      </Card>

      {job && (
        <Card>
          <CardContent sx={{ display: 'grid', gap: 2 }}>
            <Typography variant="h6">
              {job.status === 'failed'
                ? `Import of ${job.batch} failed`
                : importing
                  ? `Reading ${job.batch}…`
                  : aiDone
                    ? `${job.batch} is ready`
                    : `${job.batch}: the AI is reading the abstracts…`}
            </Typography>
            {job.status === 'failed' && (
              <Alert severity="error">
                The file could not be read. Check that it has the columns Project Title and Project
                Abstract.
              </Alert>
            )}
            {(importing || (progress && !aiDone)) && <LinearProgress />}
            {job.status === 'completed' && (
              <Box sx={{ display: 'flex', gap: 1.5, flexWrap: 'wrap' }}>
                <Stat label="Rows in the file" value={job.total_rows} />
                <Stat label="New projects" value={job.created_count} color="success.main" />
                <Stat label="Repeated in the file (skipped)" value={job.duplicate_count} />
                {job.failed_count > 0 && (
                  <Stat label="Rows with errors" value={job.failed_count} color="error.main" />
                )}
                {progress && (
                  <Stat
                    label="AI processed"
                    value={`${progress.completed} / ${progress.total}`}
                    color="primary.main"
                  />
                )}
              </Box>
            )}
            {earlier > 0 && (
              <Alert
                severity="info"
                action={
                  <Button component={RouterLink} to="/admin/projects" color="inherit" size="small">
                    Review
                  </Button>
                }
              >
                {earlier} project(s) look like a project of an earlier batch. They are kept (the
                idea was built again); check them in Past projects → To review.
              </Alert>
            )}
            {aiDone && (
              <Alert severity="success">New ideas are now compared with {job.batch} as well.</Alert>
            )}
          </CardContent>
        </Card>
      )}
    </Box>
  );
}
