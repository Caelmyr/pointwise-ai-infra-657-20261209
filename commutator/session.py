from commutator.batch_decisions.contracts import BatchError
from commutator.batch_decisions.service import BatchDecisions
from commutator.batch_decisions.support import TicketLookup
from commutator.batch_decisions.wire import (decode_confirmation, decode_pair, decode_probe, decode_ticket,
                                             open_parameters, operation, shape)
from commutator.gradient_packets.assembly import assemble
from commutator.gradient_packets.contracts import InvalidPacket, Ticket
from commutator.gradient_packets.samples import collect_samples
from commutator.gradient_packets.service import describe
from commutator.model_revisions.contracts import ModelError
from commutator.model_revisions.probes import compare, compare_revisions, history_page
from commutator.model_revisions.service import Revisions


class Session:
    def __init__(self):
        self.model = None
        self.batches = None
        self.operations = {'round': self.apply_round, 'pending': self.pending, 'confirm': self.confirm,
                           'probe': self.probe, 'ticket': self.ticket, 'inspect': self.inspect,
                           'close': self.close, 'packet_info': self.packet_info,
                           'summarize': self.summarize, 'compare': self.compare,
                           'history': self.history, 'assemble': self.assemble,
                           'compare_revisions': self.compare_revisions,
                           'lookup_tickets': self.lookup_tickets}

    def error(self, code, message):
        result = {'error': code, 'message': message}
        if self.model is not None:
            result['revision'] = self.model.current.revision
        return result

    def handle(self, message):
        try:
            name = operation(message)
            if name == 'open':
                return self.open(message)
            handler = self.operations.get(name)
            if handler is None:
                raise BatchError('unknown_operation', 'operation is not supported')
            if self.model is None and name not in ('packet_info', 'summarize', 'assemble'):
                raise BatchError('no_session', 'open a bench session first')
            return handler(message)
        except InvalidPacket as error:
            return self.error('invalid_packet', str(error))
        except (BatchError, ModelError) as error:
            return self.error(error.code, str(error))

    def open(self, message):
        weight, capacity = open_parameters(message)
        model = Revisions(weight, capacity)
        self.model = model
        self.batches = BatchDecisions(model)
        return model.current.wire()

    def apply_round(self, message):
        return self.batches.apply(decode_pair(message))

    def pending(self, message):
        shape(message, ('op',))
        return self.batches.pending()

    def confirm(self, message):
        return self.batches.confirm(decode_confirmation(message))

    def probe(self, message):
        return self.model.probe(*decode_probe(message))

    def ticket(self, message):
        return self.batches.ticket(decode_ticket(message))

    def packet_info(self, message):
        raw = shape(message, ('op', 'ticket'))
        return describe(Ticket.decode(raw['ticket']))

    def summarize(self, message):
        raw = shape(message, ('op', 'origin', 'samples'))
        return collect_samples(raw['origin'], raw['samples'])

    def assemble(self, message):
        raw = shape(message, ('op', 'ticket', 'workers'))
        return assemble(raw['ticket'], raw['workers'])

    def lookup_tickets(self, message):
        raw = shape(message, ('op', 'tickets'), ('unresolved_only',))
        return TicketLookup.decode(raw['tickets'], raw.get('unresolved_only', False)).read(self.batches)

    def compare_revisions(self, message):
        raw = shape(message, ('op', 'source', 'target', 'probes'))
        return compare_revisions(self.model, raw['source'], raw['target'], raw['probes'])

    def compare(self, message):
        raw = shape(message, ('op', 'probes'))
        return compare(self.model, raw['probes'])

    def history(self, message):
        raw = shape(message, ('op',), ('after', 'limit'))
        return history_page(self.model, raw.get('after', -1), raw.get('limit', 20))

    def inspect(self, message):
        shape(message, ('op',))
        return self.model.inspect() | self.batches.inspect()

    def close(self, message):
        shape(message, ('op',))
        summary = self.inspect({'op': 'inspect'})
        self.model = None
        self.batches = None
        return {'state': 'closed'} | summary
