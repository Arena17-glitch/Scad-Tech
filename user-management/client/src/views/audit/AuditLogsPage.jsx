import { useCallback, useEffect, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Chip,
  FormControl,
  IconButton,
  InputAdornment,
  InputLabel,
  MenuItem,
  Select,
  Skeleton,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TablePagination,
  TableRow,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import { IconRefresh, IconSearch } from '@tabler/icons-react';
import DashboardCard from '../../components/DashboardCard';
import auditApi from '../../api/audit.api';
import {
  formatDateTime,
  getAuditActionStyle,
  parseApiError,
  unwrapListResponse,
  useDebouncedValue,
} from '../shared/rbacHelpers';

const AUDIT_ACTIONS = [
  'LOGIN',
  'REGISTER',
  'USER_CREATED',
  'USER_UPDATED',
  'USER_STATUS_CHANGED',
  'USER_ROLE_CHANGED',
  'USER_DELETED',
  'ROLE_CREATED',
  'ROLE_UPDATED',
  'ROLE_DELETED',
  'PASSWORD_CHANGED',
];

function formatDetails(details) {
  if (!details || (typeof details === 'object' && Object.keys(details).length === 0)) {
    return '—';
  }
  return typeof details === 'string' ? details : JSON.stringify(details);
}

export default function AuditLogsPage() {
  const [logs, setLogs] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [searchInput, setSearchInput] = useState('');
  const debouncedSearch = useDebouncedValue(searchInput, 350);
  const [actionFilter, setActionFilter] = useState('');
  const [page, setPage] = useState(0);
  const [rowsPerPage, setRowsPerPage] = useState(20);

  const fetchLogs = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await auditApi.list({
        page: page + 1,
        page_size: rowsPerPage,
        action: actionFilter,
        search: debouncedSearch.trim(),
      });
      const { items, count } = unwrapListResponse(data);
      setLogs(items);
      setTotalCount(count);
    } catch (err) {
      setError(parseApiError(err, 'Failed to load audit logs.').message);
    } finally {
      setLoading(false);
    }
  }, [page, rowsPerPage, actionFilter, debouncedSearch]);

  useEffect(() => {
    fetchLogs();
  }, [fetchLogs]);

  return (
    <Box>
      <DashboardCard
        title="Security & RBAC Audit Logs"
        subtitle="Track authentication events, role assignments, and user account changes"
        action={
          <Tooltip title="Refresh audit logs">
            <IconButton onClick={fetchLogs} size="small" sx={{ border: '1px solid #E5EAEF' }}>
              <IconRefresh size={18} />
            </IconButton>
          </Tooltip>
        }
      >
        {error && (
          <Alert severity="error" sx={{ mb: 2.5, borderRadius: '7px' }}>
            {error}
          </Alert>
        )}

        <Stack
          direction={{ xs: 'column', md: 'row' }}
          spacing={2}
          sx={{ mb: 3 }}
          alignItems={{ md: 'center' }}
        >
          <TextField
            size="small"
            placeholder="Search actor, target, or IP..."
            value={searchInput}
            onChange={(e) => {
              setSearchInput(e.target.value);
              setPage(0);
            }}
            sx={{ minWidth: { md: 280 }, flex: 1 }}
            InputProps={{
              startAdornment: (
                <InputAdornment position="start">
                  <IconSearch size={18} color="#5A6A85" />
                </InputAdornment>
              ),
            }}
          />

          <FormControl size="small" sx={{ minWidth: 220 }}>
            <InputLabel id="audit-action-label">Action Type</InputLabel>
            <Select
              labelId="audit-action-label"
              label="Action Type"
              value={actionFilter}
              onChange={(e) => {
                setActionFilter(e.target.value);
                setPage(0);
              }}
            >
              <MenuItem value="">All Actions</MenuItem>
              {AUDIT_ACTIONS.map((act) => (
                <MenuItem key={act} value={act}>
                  {act}
                </MenuItem>
              ))}
            </Select>
          </FormControl>

          {(searchInput || actionFilter) && (
            <Button
              variant="text"
              color="inherit"
              size="small"
              onClick={() => {
                setSearchInput('');
                setActionFilter('');
                setPage(0);
              }}
            >
              Clear
            </Button>
          )}
        </Stack>

        <TableContainer>
          <Table sx={{ minWidth: 760 }}>
            <TableHead>
              <TableRow sx={{ '& th': { fontWeight: 600, color: '#2A3547', borderColor: '#E5EAEF' } }}>
                <TableCell>Timestamp</TableCell>
                <TableCell>Actor</TableCell>
                <TableCell>Action</TableCell>
                <TableCell>Target</TableCell>
                <TableCell>IP Address</TableCell>
                <TableCell>Details</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {loading ? (
                Array.from({ length: 6 }).map((_, idx) => (
                  <TableRow key={idx}>
                    <TableCell colSpan={6}>
                      <Skeleton height={40} />
                    </TableCell>
                  </TableRow>
                ))
              ) : logs.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={6} align="center" sx={{ py: 5 }}>
                    <Typography variant="body1" color="text.secondary">
                      No audit events recorded yet.
                    </Typography>
                  </TableCell>
                </TableRow>
              ) : (
                logs.map((log) => {
                  const actionStyle = getAuditActionStyle(log.action);
                  const actorLabel =
                    log.actor?.email || log.actor_email || log.actor?.full_name || 'System';
                  const detailsText = formatDetails(log.details);

                  return (
                    <TableRow key={log.id} hover sx={{ '& td': { borderColor: '#E5EAEF' } }}>
                      <TableCell sx={{ whiteSpace: 'nowrap' }}>
                        <Typography variant="body2" color="#5A6A85">
                          {formatDateTime(log.created_at)}
                        </Typography>
                      </TableCell>

                      <TableCell>
                        <Typography variant="subtitle2" fontWeight={600} color="#2A3547">
                          {actorLabel}
                        </Typography>
                      </TableCell>

                      <TableCell>
                        <Chip
                          label={log.action}
                          size="small"
                          sx={{
                            fontWeight: 600,
                            fontSize: '0.72rem',
                            bgcolor: actionStyle.bg,
                            color: actionStyle.color,
                            borderRadius: '6px',
                          }}
                        />
                      </TableCell>

                      <TableCell>
                        <Typography variant="body2" color="#2A3547">
                          {log.target_type ? `${log.target_type}: ` : ''}
                          {log.target_label || log.target_id || '—'}
                        </Typography>
                      </TableCell>

                      <TableCell>
                        <Typography variant="caption" color="#5A6A85" sx={{ fontFamily: 'monospace' }}>
                          {log.ip_address || '—'}
                        </Typography>
                      </TableCell>

                      <TableCell sx={{ maxWidth: 240 }}>
                        <Tooltip title={detailsText}>
                          <Typography
                            variant="caption"
                            color="#5A6A85"
                            noWrap
                            display="block"
                            sx={{ maxWidth: 220 }}
                          >
                            {detailsText}
                          </Typography>
                        </Tooltip>
                      </TableCell>
                    </TableRow>
                  );
                })
              )}
            </TableBody>
          </Table>
        </TableContainer>

        <TablePagination
          component="div"
          count={totalCount}
          page={page}
          onPageChange={(_, nextPage) => setPage(nextPage)}
          rowsPerPage={rowsPerPage}
          onRowsPerPageChange={(e) => {
            setRowsPerPage(parseInt(e.target.value, 10));
            setPage(0);
          }}
          rowsPerPageOptions={[10, 20, 50]}
        />
      </DashboardCard>
    </Box>
  );
}
