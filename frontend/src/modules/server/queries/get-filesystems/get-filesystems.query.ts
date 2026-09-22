import type { Observable } from 'rxjs';

import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { ServerFilesystem } from './get-filesystems.model';

export class GetFilesystemsQuery implements IQuery<ServerFilesystem[]> {
  execute(handler: QueriesHandlerService): Observable<ServerFilesystem[]> {
    return handler.http.get<ServerFilesystem[]>('/server/filesystems');
  }
}
