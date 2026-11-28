terraform {
  required_version = ">= 1.6.0"
}

module "dual_stack" {
  source      = "../../modules/dual-stack-vpc"
  segment_id  = "seg-lagos-core-01"
  ipv6_prefix = "2001:db8:1001::/64"
}

module "nat64" {
  source = "../../modules/nat64-dns64"
}

output "estate_plan" {
  value = {
    segment = module.dual_stack.segment_summary
    nat64   = module.nat64.nat64_prefix
  }
}
