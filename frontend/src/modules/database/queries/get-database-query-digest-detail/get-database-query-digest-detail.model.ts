import type { DatabaseSectionStatus } from '../get-database-schemas/get-database-schemas.model';
import type { DatabaseQueryDigestItem } from '../get-database-query-digests/get-database-query-digests.model';

export interface DatabaseQueryTableReference { schema: string | null; table: string; alias: string | null }
export interface DatabaseQueryColumnReference { name: string; qualifier: string | null; resolved_table: string | null; expression: string }
export interface DatabaseQueryCondition { expression: string; resolved_expression: string; columns: DatabaseQueryColumnReference[] }
export interface DatabaseQueryStructure {
  status: 'available' | 'not_applicable' | 'unavailable';
  message: string;
  statement_type: string | null;
  schemas: string[];
  tables: DatabaseQueryTableReference[];
  aliases: { alias: string; schema: string | null; table: string }[];
  selected_columns: DatabaseQueryColumnReference[];
  where_conditions: DatabaseQueryCondition[];
  joins: { join_type: string; table: DatabaseQueryTableReference | null; condition: DatabaseQueryCondition | null }[];
  group_by: string[];
  order_by: string[];
  limit: string | null;
  has_subqueries: boolean;
  ctes: string[];
}
export interface DatabaseQueryDigestDetail {
  status: DatabaseSectionStatus;
  message: string;
  digest: DatabaseQueryDigestItem | null;
  structure: DatabaseQueryStructure | null;
  related_indexes: { column: string; resolved_table: string | null; index_name: string; index_columns: string[] }[];
}
