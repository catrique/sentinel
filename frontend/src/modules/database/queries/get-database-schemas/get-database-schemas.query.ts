import type { Observable } from 'rxjs';
import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { DatabaseSchemas } from './get-database-schemas.model';

export class GetDatabaseSchemasQuery implements IQuery<DatabaseSchemas> {
  execute(handler: QueriesHandlerService): Observable<DatabaseSchemas> {
    return handler.http.get<DatabaseSchemas>('/database/schemas');
  }
}
