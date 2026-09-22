import { DataTable } from '../../../../shared/components/DataTable/DataTable';
import type { TableColumn } from '../../../../shared/components/DataTable/DataTable.types';
import { formatNumber } from '../../../../shared/utils/format';
import { formatBytes } from '../../helpers/database-format';
import type { DatabaseSchemaItem } from '../../queries/get-database-schemas/get-database-schemas.model';
import styles from './DatabaseSchemaTable.module.css';

const columns: TableColumn<DatabaseSchemaItem>[] = [
  { key: 'schema', label: 'Banco', render: (row) => <code className={styles.name}>{row.schema}</code> },
  { key: 'tables', label: 'Tabelas', numeric: true, render: (row) => formatNumber(row.tables) },
  { key: 'size', label: 'Tamanho', numeric: true, render: (row) => formatBytes(row.size_bytes) },
];

export function DatabaseSchemaTable({ schemas }: { schemas: readonly DatabaseSchemaItem[] }) {
  return <DataTable columns={columns} rows={schemas} rowKey={(row) => row.schema} caption='Bancos acessíveis ao usuário de monitoramento' />;
}
