import type { Observable } from 'rxjs';

import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { ServerNetworkInterface } from './get-network-interfaces.model';

export class GetNetworkInterfacesQuery
  implements IQuery<ServerNetworkInterface[]>
{
  execute(
    handler: QueriesHandlerService,
  ): Observable<ServerNetworkInterface[]> {
    return handler.http.get<ServerNetworkInterface[]>('/server/network/interfaces');
  }
}
