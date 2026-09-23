import type { Observable } from 'rxjs';
import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { DatabaseQueryDigests } from '../get-database-query-digests/get-database-query-digests.model';

export class GetDatabaseTableQueriesQuery implements IQuery<DatabaseQueryDigests> {
  constructor(private readonly schema: string, private readonly table: string) {}

  execute(handler: QueriesHandlerService): Observable<DatabaseQueryDigests> {
    return handler.http.get<DatabaseQueryDigests>(
      `/database/tables/${encodeURIComponent(this.schema)}/${encodeURIComponent(this.table)}/queries?page=1&page_size=25`,
    );
  }
}
