/* Embench board support for gem5 SE mode: no board initialisation, the
   triggers only mark the measured region (visible in an Exec trace). */
#include <support.h>

void
initialise_board ()
{
}

void __attribute__ ((noinline)) __attribute__ ((externally_visible))
start_trigger ()
{
}

void __attribute__ ((noinline)) __attribute__ ((externally_visible))
stop_trigger ()
{
}
