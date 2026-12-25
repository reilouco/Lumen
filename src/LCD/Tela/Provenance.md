## Biblioteca de tela

A pasta Vendor contém, sem alterações de código, LcdDevice.cs e as três classes nativas de [SaLei86/FanLCD](https://github.com/SaLei86/FanLCD/tree/f92b78ba9956f9fe31f01ce4de96d7e545651fc1/src/FanLCD) sob licença MIT. A licença acompanha a compilação. O registro de mensagens foi substituído por uma implementação local vazia para não coletar números de série.

O executável recebe apenas pixels BGR de 400 × 400 pela entrada padrão. A biblioteca cuida da comunicação com o LCD. O processo não inicia nem interrompe serviços. Ele usa a lista de dispositivos do Windows para localizar uma única SL Wireless LCD 1CBE:0005. Não inclui a interface, o atualizador, os sensores, os temas nem o monitoramento de terceiros.

Os modos --inventario e --simular não abrem o LCD. O modo --tela requer uma escolha explícita no SL Studio. A imagem pode permanecer na tela até o próximo aplicativo ou a próxima inicialização do equipamento.
