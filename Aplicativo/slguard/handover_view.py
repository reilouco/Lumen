"""Janela de leitura única. Não consulta o Windows ao desenhar os elementos."""
from slstudio import ui_local as tk
from .charts import BG,PANEL,FIELD,FG,SOFT,TEAL,AMBER,BLUE,CORAL,EDGE


def show(app,result,*,hidden=False):
    q=app.q
    view=tk.Toplevel(app.root,bg=BG)
    view.withdraw()
    if hidden:view.attributes('-alpha',0)
    view.title('SL LCD  ·  Conferir controle')
    view.transient(app.root)
    view.resizable(False,False)
    view.bind('<Escape>',lambda _:view.destroy())
    body=app.box(view)
    body.pack(fill='both',expand=True,padx=q(22),pady=q(17))
    head=app.box(body)
    head.pack(fill='x')
    app.label(head,'CONTROLE DO CPU_FAN',12,TEAL,True).pack(side='left')
    app.label(head,'CONSULTA PONTUAL    /    SOMENTE LEITURA',11,SOFT,True).pack(side='right')
    color=(CORAL if result.code in ('zero','historico_alerta','original_sem_retorno') else
           BLUE if result.code=='original' else TEAL if result.code=='sem_indicios' else AMBER)
    app.label(body,result.title,21,color,True,wrap=634).pack(anchor='w',pady=(q(11),q(5)))
    app.label(body,result.action,14,FG,wrap=634).pack(anchor='w',pady=(0,q(12)))
    grid=app.panel(body,15,7)
    grid.pack(fill='x')
    grid.grid_columnconfigure(1,weight=1)
    for i,(name,detail) in enumerate(result.details):
        if i:
            tk.Frame(grid,height=q(1),bg=EDGE).grid(row=i*2-1,column=0,columnspan=2,sticky='ew')
        app.label(grid,name,13,SOFT,wrap=205).grid(row=i*2,column=0,sticky='w',pady=q(6),padx=(0,q(18)))
        value=app.label(grid,detail,13,FG,True,wrap=368)
        value.configure(justify='right')
        value.grid(row=i*2,column=1,sticky='e',pady=q(6))
    app.label(body,'Os serviços mostram o estado atual e o tipo de início. Somente as anotações salvas entram na comparação. A consulta não altera o giro nem a configuração do PC.',12,SOFT,wrap=634).pack(anchor='w',pady=(q(11),q(8)))
    bottom=app.box(body)
    bottom.pack(fill='x')
    app.label(bottom,'Para atualizar, feche e consulte de novo.',12,SOFT).pack(side='left')
    app.button(bottom,'Fechar',view.destroy,FIELD,TEAL,13).pack(side='right')
    view.update_idletasks()
    w=max(q(680),view.winfo_reqwidth())
    h=view.winfo_reqheight()
    x=app.root.winfo_rootx()+(app.root.winfo_width()-w)//2
    y=app.root.winfo_rooty()+(app.root.winfo_height()-h)//2
    view.geometry(f'{w}x{h}{x:+d}{y:+d}')
    view.deiconify()
    if not hidden:view.focus_set()
    return view

