using static Nucleo.Simulation;
namespace Nucleo;

internal sealed class UpgradeTest(int fault):IEdition
{
    bool proof,changed,started,restored;
    void On(int at){if(fault==at)throw new IOException();}
    public void SaveProof(){On(1);proof=true;On(2);}
    public void Promote()
    {
        Require(proof&&!changed,"aprovação antes da troca");
        On(3);changed=true;On(4);
    }
    public void StartAndCheck()
    {
        Require(changed&&!restored,"partida do pacote certo");
        On(5);started=true;On(6);
    }
    public void Previous()
    {
        On(7);
        changed=proof=started=false;
        restored=true;
    }
    internal static void Test()
    {
        foreach(bool valid in new[]{true,false})
        for(int fail=0;fail<=7;fail++)
        {
            var service=new UpgradeTest(fail);
            int result=Promotion.Finish(service,valid);
            if(valid&&fail is 0 or 7)
                Require(result==4&&service.started&&service.proof&&!service.restored,"nova versão verificada");
            else if(fail==7)
                Require(result==3&&!service.restored,"avisar quando não houver retomada");
            else
                Require(result==2&&!service.proof&&!service.changed&&!service.started&&service.restored,
                        "não confundir aprovação com instalação "+fail);
        }
    }
}
