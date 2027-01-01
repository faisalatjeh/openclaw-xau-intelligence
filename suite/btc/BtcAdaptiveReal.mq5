#property strict
#property version "1.30"
// This EA can trade real money. Explicitly bind it to one local terminal account.
input bool AllowReal=false;
input long ExpectedLogin=0;
input string ExpectedServer="";
const bool UseFixed006=true;

bool SelectedAccount(long mode,long login,string server)
{
   return AllowReal && mode==ACCOUNT_TRADE_MODE_REAL && ExpectedLogin>0 &&
          login==ExpectedLogin && ExpectedServer!="" && server==ExpectedServer;
}
#include "BtcAdaptiveCore.mqh"
