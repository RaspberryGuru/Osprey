#@title 4 · Start or resume the campaign
def run_all():
    status='Interrupted'
    try:
        status=campaign()
    except Paused as err:
        status=str(err)
    except (Exception,KeyboardInterrupt) as err:
        status='Interrupted '+str(err)[:160]
        raise
    finally:
        print(status,heartbeat())
        publish(status)
        if any(r['ok'] and r['spec']['alpha']==2 and r['spec']['n']==6 and r['spec']['dt']==1 and not r['spec']['e'] for r in records()):
            export_surface(state['best'])
        package()
        print('Your runtime is still connected. Disconnect manually to stop billing.')
run_all()
