#include "house/panorama_places.h"
#include "house/archive_node.h"
#undef HOUSE_ROW_PLUGIN
#define HOUSE_ROW_PLUGIN(x)
#include "remote_session.cpp"
#include "vcr_capture.cpp"
#include "panorama_places.cpp"
