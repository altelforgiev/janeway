import maxminddb, ipaddress, collections, sys
db=sys.argv[1]
want=[(132203,'Tencent Cloud (Tencent Building, Kejizhongyi Avenue)'),(136907,'Huawei Cloud (PetalBot)'),(32934,'Meta (meta-webindexer, meta-externalagent, link previews)'),(150436,'BytePlus')]
r=maxminddb.open_database(db)
nets=collections.defaultdict(list)
for net,rec in r:
    a=rec.get('autonomous_system_number')
    if a in dict(want): nets[a].append(ipaddress.ip_network(str(net)))
out=[]
for a,name in want:
    out.append(f'    # AS{a} {name}')
    for n in sorted(ipaddress.collapse_addresses([x for x in nets[a] if x.version==4]))+sorted(ipaddress.collapse_addresses([x for x in nets[a] if x.version==6])):
        out.append(f'    "{n}",')
print('\n'.join(out))
